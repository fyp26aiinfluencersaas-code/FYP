"""Account analytics for the dashboard (roadmap Phase 3, item 5).

Built from imported reels only. Missing metrics count as no data rather than zero in averages,
but as zero in totals, because a total of "unknown" would hide every other reel.
"""

import math
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from statistics import mean, median
from typing import Literal
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.periods import Period, as_utc, last_days
from app.models.dna import DnaRecordRow
from app.models.reel import Reel, ReelSource
from ml.dna.schema import HookType

DEFAULT_PERIOD_DAYS = 30
# Past this many days the chart shows one point per week, so it stays readable.
WEEKLY_TREND_AFTER_DAYS = 120
METRICS = ("views", "reach", "saves", "shares")


class Totals(BaseModel):
    views: float
    reach: float
    saves: float
    shares: float
    avg_watch_time_s: float


class TrendPoint(BaseModel):
    date: str
    views: int


class FormatPerformance(BaseModel):
    hook_type: HookType
    reels: int
    median_outlier: float


class AnalyticsOverview(BaseModel):
    """Field names match apps/web. `change` is the fraction up or down on the previous period of the same
    length, and null for all time, which has nothing before it. `start` and `end` are the first and last
    day shown. Trend points are views of the reels posted on each day, or in each week from `trend_bucket`.
    """

    period_days: int
    start: date
    end: date
    totals: Totals
    change: Totals | None
    trend_bucket: Literal["day", "week"]
    trend: list[TrendPoint]
    best_formats: list[FormatPerformance]


def _totals(reels: list[Reel]) -> Totals:
    watch = [r.avg_watch_time_s for r in reels if r.avg_watch_time_s is not None]
    return Totals(
        **{metric: float(sum(getattr(r, metric) or 0 for r in reels)) for metric in METRICS},
        avg_watch_time_s=round(mean(watch), 2) if watch else 0.0,
    )


def _change(current: Totals, previous: Totals) -> Totals:
    def ratio(now: float, before: float) -> float:
        return round((now - before) / before, 4) if before else 0.0

    return Totals(
        **{field: ratio(getattr(current, field), getattr(previous, field)) for field in Totals.model_fields}
    )


def _days_shown(period: Period, reels: list[Reel]) -> tuple[date, date]:
    """All time starts at the oldest reel. Other periods show as many days as they last."""
    last = (period.end - timedelta(microseconds=1)).date()
    if period.start is None:
        return min((as_utc(r.posted_at).date() for r in reels if r.posted_at), default=last), last
    days = math.ceil((period.end - period.start) / timedelta(days=1))
    return last - timedelta(days=days - 1), last


def _trend(reels: list[Reel], first: date, last: date) -> tuple[Literal["day", "week"], list[TrendPoint]]:
    days = (last - first).days + 1
    step = 7 if days > WEEKLY_TREND_AFTER_DAYS else 1
    by_bucket: dict[int, int] = defaultdict(int)
    for reel in reels:
        if reel.posted_at is not None:
            day = as_utc(reel.posted_at).date()
            if first <= day <= last:
                by_bucket[(day - first).days // step] += reel.views or 0
    points = [
        TrendPoint(date=(first + timedelta(days=index * step)).isoformat(), views=by_bucket[index])
        for index in range(math.ceil(days / step))
    ]
    return ("week" if step == 7 else "day"), points


async def _best_formats(session: AsyncSession, user_id: UUID) -> list[FormatPerformance]:
    rows = (
        await session.execute(
            select(DnaRecordRow.hook_type, Reel.outlier_score)
            .join(Reel, Reel.id == DnaRecordRow.reel_id)
            .where(Reel.user_id == user_id, Reel.source == ReelSource.OWN, Reel.outlier_score.is_not(None))
        )
    ).all()
    grouped: dict[str, list[float]] = defaultdict(list)
    for hook_type, score in rows:
        if score is not None:  # the query filters these out, this tells the type checker
            grouped[str(hook_type)].append(float(score))
    formats = [
        FormatPerformance(
            hook_type=HookType(kind), reels=len(scores), median_outlier=round(median(scores), 2)
        )
        for kind, scores in grouped.items()
    ]
    return sorted(formats, key=lambda item: item.median_outlier, reverse=True)


async def overview(
    session: AsyncSession, user_id: UUID, period: Period | None = None, now: datetime | None = None
) -> AnalyticsOverview:
    period = period or last_days(DEFAULT_PERIOD_DAYS, now or datetime.now(UTC))
    previous = period.previous()
    query = select(Reel).where(Reel.user_id == user_id, Reel.source == ReelSource.OWN)
    earliest = previous.start if previous else period.start
    if earliest is not None:
        query = query.where(Reel.posted_at >= earliest)
    own = list((await session.execute(query)).scalars())

    current = [reel for reel in own if period.contains(reel.posted_at)]
    totals = _totals(current)
    change = None
    if previous is not None:
        change = _change(totals, _totals([reel for reel in own if previous.contains(reel.posted_at)]))
    first, last = _days_shown(period, current)
    bucket, trend = _trend(current, first, last)
    return AnalyticsOverview(
        period_days=(last - first).days + 1,
        start=first,
        end=last,
        totals=totals,
        change=change,
        trend_bucket=bucket,
        trend=trend,
        best_formats=await _best_formats(session, user_id),
    )
