"""Loads and saves variant learner beliefs (`bandit_beliefs`), per creator and shared."""

from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.experiment import BanditBelief
from ml.bandit.thompson import BanditState, Belief, Features, with_shared_prior


async def _load(session: AsyncSession, user_id: UUID | None) -> BanditState:
    owner = BanditBelief.user_id.is_(None) if user_id is None else BanditBelief.user_id == user_id
    rows = (await session.execute(select(BanditBelief).where(owner))).scalars()
    return BanditState({(row.feature, row.value): Belief(alpha=row.alpha, beta=row.beta) for row in rows})


async def state_for(session: AsyncSession, user_id: UUID) -> BanditState:
    """The creator's own beliefs on top of the shared prior."""
    return with_shared_prior(await _load(session, user_id), await _load(session, None))


async def _add_evidence(
    session: AsyncSession, owner: UUID | None, feature: str, value: str, success: bool
) -> bool:
    """Adds one result in SQL, so two workers can't overwrite each other. False if no row yet."""
    owner_filter = BanditBelief.user_id.is_(None) if owner is None else BanditBelief.user_id == owner
    column = BanditBelief.alpha if success else BanditBelief.beta
    result = await session.execute(
        update(BanditBelief)
        .where(owner_filter, BanditBelief.feature == feature, BanditBelief.value == value)
        .values({column: column + 1})
        .execution_options(synchronize_session=False)
    )
    return bool(getattr(result, "rowcount", 0))


async def record_outcome(session: AsyncSession, user_id: UUID, features: Features, success: bool) -> None:
    """Updates the creator's beliefs and the shared ones. The caller commits.

    Safe when two winners are recorded at once: increments run in SQL, and if both try to
    create the same row, the unique index stops the second, which then adds to the first.
    """
    for owner in (user_id, None):
        for feature, value in features.items():
            if await _add_evidence(session, owner, feature, value, success):
                continue
            row = BanditBelief(
                user_id=owner,
                feature=feature,
                value=value,
                alpha=2.0 if success else 1.0,
                beta=1.0 if success else 2.0,
            )
            try:
                async with session.begin_nested():
                    session.add(row)
            except IntegrityError:
                # Another worker created it between our update and insert.
                await _add_evidence(session, owner, feature, value, success)
