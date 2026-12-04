from uuid import UUID

from pydantic import BaseModel

from ml.comments.labels import CommentLabel


class LabelCount(BaseModel):
    label: CommentLabel
    count: int


class CommentSummaryOut(BaseModel):
    """Comments posted in the period. `total` and `by_label` count classified comments only.
    `imported` counts every imported comment, classified or not. `period_days` is null for all time.
    """

    total: int
    imported: int
    period_days: int | None
    by_label: list[LabelCount]


class CommentThemeOut(BaseModel):
    id: UUID
    theme: str
    size: int
    dominant_label: CommentLabel
    examples: list[str]
    idea: str


class SyncResult(BaseModel):
    """The `result` of a comments.sync job."""

    labelled: int
    themes: int
