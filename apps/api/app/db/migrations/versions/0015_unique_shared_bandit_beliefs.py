"""one shared bandit belief per feature value

The unique constraint on (user_id, feature, value) doesn't cover the shared prior, because
its user_id is null and Postgres treats nulls as distinct. A partial unique index does.
Duplicates made before this are merged first: their evidence (alpha - 1, beta - 1) adds up.

Revision ID: 0015
Revises: 0014
"""

import sqlalchemy as sa
from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None

SHARED = "user_id IS NULL"


def _merge_shared_duplicates() -> None:
    connection = op.get_bind()
    duplicates = connection.execute(
        sa.text(
            "SELECT feature, value FROM bandit_beliefs WHERE user_id IS NULL "
            "GROUP BY feature, value HAVING COUNT(*) > 1"
        )
    ).all()
    for feature, value in duplicates:
        rows = connection.execute(
            sa.text(
                "SELECT id, alpha, beta FROM bandit_beliefs "
                "WHERE user_id IS NULL AND feature = :feature AND value = :value"
            ),
            {"feature": feature, "value": value},
        ).all()
        keep, *drop = rows
        alpha = 1.0 + sum(row.alpha - 1.0 for row in rows)
        beta = 1.0 + sum(row.beta - 1.0 for row in rows)
        connection.execute(
            sa.text("UPDATE bandit_beliefs SET alpha = :alpha, beta = :beta WHERE id = :id"),
            {"alpha": alpha, "beta": beta, "id": keep.id},
        )
        for row in drop:
            connection.execute(sa.text("DELETE FROM bandit_beliefs WHERE id = :id"), {"id": row.id})


def upgrade() -> None:
    _merge_shared_duplicates()
    op.create_index(
        "uq_bandit_beliefs_shared",
        "bandit_beliefs",
        ["feature", "value"],
        unique=True,
        postgresql_where=sa.text(SHARED),
        sqlite_where=sa.text(SHARED),
    )


def downgrade() -> None:
    op.drop_index("uq_bandit_beliefs_shared", table_name="bandit_beliefs")
