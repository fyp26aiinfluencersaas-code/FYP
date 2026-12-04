"""The date range a dashboard or comments view covers: last 30 or 90 days, all time, or chosen dates.

Custom dates are whole days in UTC, and both ends are included.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from enum import StrEnum
from typing import Annotated

from fastapi import Depends, Query, status

from app.core.errors import ApiError


class PeriodPreset(StrEnum):
    LAST_30_DAYS = "30d"
    LAST_90_DAYS = "90d"
    ALL_TIME = "all"
    CUSTOM = "custom"


PRESET_DAYS = {PeriodPreset.LAST_30_DAYS: 30, PeriodPreset.LAST_90_DAYS: 90}


def as_utc(moment: datetime) -> datetime:
    """SQLite gives back naive datetimes. Postgres keeps the zone."""
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


@dataclass(frozen=True)
class Period:
    """`start` is None for all time. `end` is not included."""

    start: datetime | None
    end: datetime

    def previous(self) -> "Period | None":
        """The same length just before this one. All time has nothing before it."""
        if self.start is None:
            return None
        return Period(start=self.start - (self.end - self.start), end=self.start)

    def contains(self, moment: datetime | None) -> bool:
        if moment is None:
            return False
        moment = as_utc(moment)
        return (self.start is None or self.start <= moment) and moment < self.end


def last_days(days: int, now: datetime) -> Period:
    return Period(start=now - timedelta(days=days), end=now)


def resolve_period(preset: PeriodPreset, start: date | None, end: date | None, now: datetime) -> Period:
    if preset is PeriodPreset.ALL_TIME:
        return Period(start=None, end=now)
    if preset is not PeriodPreset.CUSTOM:
        return last_days(PRESET_DAYS[preset], now)
    if start is None or end is None:
        raise ApiError(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "period_dates_required", "Pick a start and an end date."
        )
    if start > end:
        raise ApiError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "period_dates_reversed",
            "The start date is after the end date.",
        )
    return Period(
        start=datetime.combine(start, time.min, tzinfo=UTC),
        end=datetime.combine(end + timedelta(days=1), time.min, tzinfo=UTC),
    )


def period_query(
    period: Annotated[PeriodPreset, Query(description="Which range to show")] = PeriodPreset.LAST_30_DAYS,
    start: Annotated[date | None, Query(description="First day, for period=custom")] = None,
    end: Annotated[date | None, Query(description="Last day, included, for period=custom")] = None,
) -> Period:
    return resolve_period(period, start, end, datetime.now(UTC))


PeriodDependency = Annotated[Period, Depends(period_query)]
