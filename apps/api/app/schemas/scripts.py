from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, StringConstraints

from ml.scripts.schema import TOPIC_MAX_LENGTH, Angle, AudienceBrief, ScriptBeat, ScriptLanguage


class GenerateScriptRequest(BaseModel):
    template_id: UUID
    topic: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=TOPIC_MAX_LENGTH)]
    language: ScriptLanguage


class ScriptFromThemeRequest(BaseModel):
    """Everything else comes from the theme: topic, language, and the comments the script answers."""

    theme_id: UUID


class ScoreFactor(BaseModel):
    label: str
    impact: float


class ScoredHook(BaseModel):
    text: str
    # The hook scorer arrives in Phase 2. Until then score is null and top_factors is empty.
    score: float | None
    top_factors: list[ScoreFactor]


class ScriptOut(BaseModel):
    """Field names match apps/web."""

    id: UUID
    template_id: UUID
    topic: str
    language: ScriptLanguage
    hooks: list[ScoredHook]
    angles: list[Angle]
    body: list[ScriptBeat]
    model_version: str
    # The comment theme the script answers, when it was started from one.
    audience: AudienceBrief | None = None


class GenerateResult(BaseModel):
    """The `result` of a scripts.generate job."""

    script_id: UUID
