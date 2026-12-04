import math
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.core.pagination import Page
from app.core.periods import Period, last_days
from app.models.reel import Comment, CommentTheme
from app.schemas.comments import CommentSummaryOut, CommentThemeOut, LabelCount
from ml.comments.keyword_replies import RULE_VERSION as KEYWORD_RULE_VERSION
from ml.comments.labels import CommentLabel
from ml.scripts.schema import MAX_AUDIENCE_COMMENTS, AudienceBrief

SUMMARY_PERIOD_DAYS = 30


async def summary(
    session: AsyncSession, user_id: UUID, period: Period | None = None, now: datetime | None = None
) -> CommentSummaryOut:
    period = period or last_days(SUMMARY_PERIOD_DAYS, now or datetime.now(UTC))
    # All time also counts comments Instagram gave no date for.
    in_period = [Comment.user_id == user_id]
    if period.start is not None:
        in_period += [Comment.posted_at >= period.start, Comment.posted_at < period.end]
    imported = int((await session.execute(select(func.count()).where(*in_period))).scalar_one())
    query = (
        select(Comment.label, func.count())
        .where(*in_period, Comment.label.is_not(None))
        .group_by(Comment.label)
    )
    counts = {str(label): int(count) for label, count in (await session.execute(query)).all()}
    keyword_replies = int(
        (
            await session.execute(
                select(func.count()).where(*in_period, Comment.label_model_version == KEYWORD_RULE_VERSION)
            )
        ).scalar_one()
    )
    by_label = [
        LabelCount(label=label, count=counts[label.value])
        for label in CommentLabel
        if counts.get(label.value)
    ]
    by_label.sort(key=lambda item: item.count, reverse=True)
    days = None if period.start is None else math.ceil((period.end - period.start) / timedelta(days=1))
    return CommentSummaryOut(
        total=sum(counts.values()),
        imported=imported,
        keyword_replies=keyword_replies,
        period_days=days,
        by_label=by_label,
    )


async def themes(session: AsyncSession, user_id: UUID) -> Page[CommentThemeOut]:
    """At most MAX_THEMES rows, so the whole list is one page."""
    rows = list(
        (
            await session.execute(
                select(CommentTheme).where(CommentTheme.user_id == user_id).order_by(CommentTheme.size.desc())
            )
        ).scalars()
    )
    texts = await _example_texts(session, rows)
    items = [
        CommentThemeOut(
            id=row.id,
            theme=row.theme,
            size=row.size,
            dominant_label=CommentLabel(row.dominant_label),
            examples=_examples(row, texts),
            idea=row.idea,
        )
        for row in rows
    ]
    return Page[CommentThemeOut](items=items, next_cursor=None)


def theme_not_found() -> ApiError:
    return ApiError(
        status.HTTP_404_NOT_FOUND,
        "theme_not_found",
        "This theme is gone, because themes are rebuilt on every sync. Pick one from the current list.",
    )


async def theme_brief(session: AsyncSession, user_id: UUID, theme_id: UUID) -> tuple[AudienceBrief, str]:
    """The theme as a script brief, plus its idea, which becomes the script's topic."""
    row = await session.get(CommentTheme, theme_id)
    if row is None or row.user_id != user_id:
        raise theme_not_found()
    comments = _examples(row, await _example_texts(session, [row]))[:MAX_AUDIENCE_COMMENTS]
    if not comments:  # its comments were deleted since the sync
        raise theme_not_found()
    brief = AudienceBrief(
        theme=row.theme, intent=CommentLabel(row.dominant_label), size=row.size, comments=comments
    )
    return brief, row.idea


async def _example_texts(session: AsyncSession, rows: list[CommentTheme]) -> dict[UUID, str]:
    example_ids = {UUID(value) for row in rows for value in row.example_comment_ids}
    if not example_ids:
        return {}
    found = await session.execute(select(Comment.id, Comment.text).where(Comment.id.in_(example_ids)))
    return {comment_id: text for comment_id, text in found.all()}


def _examples(row: CommentTheme, texts: dict[UUID, str]) -> list[str]:
    return [texts[UUID(value)] for value in row.example_comment_ids if UUID(value) in texts]
