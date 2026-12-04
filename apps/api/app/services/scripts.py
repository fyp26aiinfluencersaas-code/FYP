from uuid import UUID

from fastapi import status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models.dna import DnaRecordRow
from app.models.job import Job
from app.models.reel import Reel
from app.models.script import Script
from app.schemas.scripts import GenerateScriptRequest, ScoredHook, ScriptOut
from app.services import comments, dna, jobs, users
from app.workers.queue import JobQueue
from app.workers.tasks import TaskName
from ml.scripts.audience import audience_language
from ml.scripts.schema import TOPIC_MAX_LENGTH, Angle, AudienceBrief, ScriptBeat, ScriptLanguage


def script_not_found() -> ApiError:
    return ApiError(status.HTTP_404_NOT_FOUND, "script_not_found", "No such script.")


def profile_missing() -> ApiError:
    return ApiError(
        status.HTTP_409_CONFLICT,
        "profile_missing",
        "Finish onboarding first, so scripts can match your niche and tone.",
    )


async def start_generation(
    session: AsyncSession, queue: JobQueue, user_id: UUID, request: GenerateScriptRequest
) -> Job:
    """Checks the template and profile before queueing, so the job can't fail for those reasons."""
    await dna.get_for_user(session, request.template_id, user_id)
    if await users.get_user(session, user_id) is None:
        raise profile_missing()
    script = Script(
        user_id=user_id, template_id=request.template_id, topic=request.topic, language=request.language.value
    )
    session.add(script)
    await session.commit()
    return await jobs.start_job(session, queue, user_id, TaskName.SCRIPTS_GENERATE, subject_id=script.id)


def no_formats() -> ApiError:
    return ApiError(
        status.HTTP_409_CONFLICT,
        "no_formats",
        "Analyse at least one reel in the DNA library first, so the script has a format to follow.",
    )


async def best_format(session: AsyncSession, user_id: UUID) -> DnaRecordRow:
    """A saved template first, then the reel that beat the creator's median by most, then the newest."""
    row = (
        await session.execute(
            select(DnaRecordRow)
            .join(Reel, Reel.id == DnaRecordRow.reel_id)
            .where(DnaRecordRow.user_id == user_id)
            .order_by(
                DnaRecordRow.is_template.desc(),
                Reel.outlier_score.desc().nulls_last(),
                DnaRecordRow.created_at.desc(),
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if row is None:
        raise no_formats()
    return row


async def start_from_theme(session: AsyncSession, queue: JobQueue, user_id: UUID, theme_id: UUID) -> Job:
    """One click from a comment theme: its idea is the topic, its comments set the tone and language."""
    audience, idea = await comments.theme_brief(session, user_id, theme_id)
    template = await best_format(session, user_id)
    if await users.get_user(session, user_id) is None:
        raise profile_missing()
    script = Script(
        user_id=user_id,
        template_id=template.id,
        topic=idea.strip()[:TOPIC_MAX_LENGTH],
        language=audience_language(audience.comments).value,
        audience=audience.model_dump(mode="json"),
    )
    session.add(script)
    await session.commit()
    return await jobs.start_job(session, queue, user_id, TaskName.SCRIPTS_GENERATE, subject_id=script.id)


async def get_ready_script(session: AsyncSession, script_id: UUID, user_id: UUID) -> ScriptOut:
    script = await session.get(Script, script_id)
    if script is None or script.user_id != user_id:
        raise script_not_found()
    if script.hooks is None or script.angles is None or script.body is None or script.model_version is None:
        raise ApiError(
            status.HTTP_409_CONFLICT, "script_not_ready", "The script is still being written. Check the job."
        )
    return ScriptOut(
        id=script.id,
        template_id=script.template_id,
        topic=script.topic,
        language=ScriptLanguage(script.language),
        hooks=[ScoredHook.model_validate(hook) for hook in script.hooks],
        angles=[Angle.model_validate(angle) for angle in script.angles],
        body=[ScriptBeat.model_validate(beat) for beat in script.body],
        model_version=script.model_version,
        audience=AudienceBrief.model_validate(script.audience) if script.audience else None,
    )
