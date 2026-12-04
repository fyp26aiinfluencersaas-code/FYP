import math
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pagination import Page
from app.core.periods import Period, last_days
from app.models.reel import Comment, CommentTheme
from app.schemas.comments import CommentSummaryOut, CommentThemeOut, LabelCount
from ml.comments.keyword_replies import RULE_VERSION as KEYWORD_RULE_VERSION
from ml.comments.labels import CommentLabel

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
    example_ids = {UUID(value) for row in rows for value in row.example_comment_ids}
    texts: dict[UUID, str] = {}
    if example_ids:
        found = await session.execute(select(Comment.id, Comment.text).where(Comment.id.in_(example_ids)))
        texts = {comment_id: text for comment_id, text in found.all()}
    items = [
        CommentThemeOut(
            id=row.id,
            theme=row.theme,
            size=row.size,
            dominant_label=CommentLabel(row.dominant_label),
            examples=[texts[UUID(value)] for value in row.example_comment_ids if UUID(value) in texts],
            idea=row.idea,
        )
        for row in rows
    ]
    return Page[CommentThemeOut](items=items, next_cursor=None)
