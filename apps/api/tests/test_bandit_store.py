import asyncio

import pytest
from alembic import command
from app.models.experiment import BanditBelief
from app.services import bandit_store
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from tests.support import USER_A, USER_B, alembic_config

FEATURES = {"hook_style": "question"}


async def _beliefs(factory: async_sessionmaker[AsyncSession]) -> list[tuple[str | None, float, float]]:
    async with factory() as session:
        rows = (await session.execute(select(BanditBelief).order_by(BanditBelief.user_id))).scalars()
        return [(str(row.user_id) if row.user_id else None, row.alpha, row.beta) for row in rows]


async def _record(factory: async_sessionmaker[AsyncSession], user: object, success: bool) -> None:
    async with factory() as session:
        await bandit_store.record_outcome(session, user, FEATURES, success)  # type: ignore[arg-type]
        await session.commit()


def test_outcomes_add_up_for_the_creator_and_one_shared_row(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    asyncio.run(_record(factory, USER_A.id, True))
    asyncio.run(_record(factory, USER_B.id, False))
    asyncio.run(_record(factory, USER_A.id, True))

    beliefs = asyncio.run(_beliefs(factory))

    shared = [b for b in beliefs if b[0] is None]
    assert shared == [(None, 3.0, 2.0)]
    assert (str(USER_A.id), 3.0, 1.0) in beliefs
    assert (str(USER_B.id), 1.0, 2.0) in beliefs


def test_the_database_refuses_a_second_shared_row(factory: async_sessionmaker[AsyncSession]) -> None:
    async def insert_twice() -> None:
        async with factory() as session:
            for _ in range(2):
                session.add(BanditBelief(user_id=None, feature="hook_style", value="list", alpha=1, beta=1))
            await session.commit()

    with pytest.raises(IntegrityError):
        asyncio.run(insert_twice())


def test_a_row_created_by_another_worker_meanwhile_still_gets_the_result(
    factory: async_sessionmaker[AsyncSession], monkeypatch: pytest.MonkeyPatch
) -> None:
    asyncio.run(_record(factory, USER_A.id, True))
    real = bandit_store._add_evidence
    missed: set[object] = set()

    async def misses_once(session: AsyncSession, owner: object, *args: object) -> bool:
        # The first update finds nothing, as if the other worker's insert wasn't committed yet.
        if owner not in missed:
            missed.add(owner)
            return False
        return await real(session, owner, *args)  # type: ignore[arg-type]

    monkeypatch.setattr(bandit_store, "_add_evidence", misses_once)

    asyncio.run(_record(factory, USER_A.id, True))

    assert sorted(asyncio.run(_beliefs(factory)), key=str) == sorted(
        [(None, 3.0, 1.0), (str(USER_A.id), 3.0, 1.0)], key=str
    )


def test_the_migration_merges_existing_shared_duplicates(database_url: str) -> None:
    config = alembic_config(database_url)
    command.upgrade(config, "0014")

    async def add_duplicates() -> None:
        engine = create_async_engine(database_url)
        async with engine.begin() as connection:
            for alpha, beta in ((3.0, 1.0), (2.0, 4.0)):
                await connection.execute(
                    text(
                        "INSERT INTO bandit_beliefs (id, user_id, feature, value, alpha, beta) "
                        "VALUES (lower(hex(randomblob(16))), NULL, 'hook_style', 'story', :alpha, :beta)"
                    ),
                    {"alpha": alpha, "beta": beta},
                )
        await engine.dispose()

    asyncio.run(add_duplicates())
    command.upgrade(config, "head")

    async def shared() -> list[tuple[float, float]]:
        engine = create_async_engine(database_url)
        async with engine.connect() as connection:
            rows = await connection.execute(
                text("SELECT alpha, beta FROM bandit_beliefs WHERE user_id IS NULL")
            )
            result = [(row.alpha, row.beta) for row in rows]
        await engine.dispose()
        return result

    # Evidence adds up: (3-1) + (2-1) successes and (1-1) + (4-1) failures, on top of the 1, 1 prior.
    assert asyncio.run(shared()) == [(4.0, 4.0)]
