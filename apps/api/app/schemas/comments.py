from uuid import UUID

from pydantic import BaseModel

from ml.comments.labels import CommentLabel


class LabelCount(BaseModel):
    label: CommentLabel
    count: int


class CommentSummaryOut(BaseModel):
    """Comments posted in the period. `total` and `by_label` count classified comments only.
    `imported` counts every imported comment, classified or not. `keyword_replies` counts the
    requests that only answer a "Comment X" call to action. `period_days` is null for all time.
    """

    total: int
    imported: int
    keyword_replies: int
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

    labelled: int  # by the model
    keyword_replies: int = 0  # labelled by the call-to-action rule
    themes: int
