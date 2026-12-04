from fastapi import APIRouter, status

from app.core.periods import PeriodDependency
from app.core.security import CurrentUserDependency
from app.db.session import SessionDependency
from app.schemas.jobs import JobAccepted
from app.services import analytics, jobs, reports
from app.services.analytics import AnalyticsOverview
from app.workers.queue import JobQueueDependency
from app.workers.tasks import TaskName
from ml.reports.weekly import WeeklyReportContent

router = APIRouter(tags=["analytics"])


@router.get("/analytics/overview")
async def read_overview(
    identity: CurrentUserDependency, session: SessionDependency, period: PeriodDependency
) -> AnalyticsOverview:
    """Imported reels posted in the period, against the same length before it. Default: last 30 days."""
    return await analytics.overview(session, identity.id, period)


@router.get("/reports/weekly")
async def read_weekly_report(
    identity: CurrentUserDependency, session: SessionDependency
) -> WeeklyReportContent:
    """The latest report. A new one is built every Monday, or on request."""
    return await reports.latest(session, identity.id)


@router.post("/reports/weekly", status_code=status.HTTP_202_ACCEPTED)
async def build_weekly_report(
    identity: CurrentUserDependency, session: SessionDependency, queue: JobQueueDependency
) -> JobAccepted:
    job = await jobs.start_job(session, queue, identity.id, TaskName.REPORTS_WEEKLY)
    return JobAccepted(job_id=job.id)
