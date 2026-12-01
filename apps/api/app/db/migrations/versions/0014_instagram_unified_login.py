"""Persist Unified Login tokens and short-lived, single-use connection state.

Revision ID: 0014
Revises: 0013
"""

import sqlalchemy as sa
from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("ig_accounts") as batch:
        batch.add_column(
            sa.Column("login_method", sa.String(32), server_default="instagram_login", nullable=False)
        )
        batch.add_column(sa.Column("client_business_id", sa.String(64), nullable=True))
        batch.add_column(sa.Column("config_id", sa.String(64), nullable=True))
        batch.alter_column("token_expires_at", existing_type=sa.DateTime(timezone=True), nullable=True)
    op.create_table(
        "instagram_connections",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), nullable=False, index=True),
        sa.Column("state_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("exchanged", sa.Boolean(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("encrypted_token", sa.Text(), nullable=True),
        sa.Column("token_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("client_business_id", sa.String(64), nullable=True),
        sa.Column("config_id", sa.String(64), nullable=False),
        sa.Column("accounts", sa.JSON(), nullable=False),
    )


def downgrade() -> None:
    count = (
        op.get_bind()
        .execute(sa.text("SELECT COUNT(*) FROM ig_accounts WHERE token_expires_at IS NULL"))
        .scalar()
    )
    if count:
        raise RuntimeError("Disconnect non-expiring Instagram accounts before downgrading.")
    op.drop_table("instagram_connections")
    with op.batch_alter_table("ig_accounts") as batch:
        batch.drop_column("config_id")
        batch.drop_column("client_business_id")
        batch.drop_column("login_method")
        batch.alter_column("token_expires_at", existing_type=sa.DateTime(timezone=True), nullable=False)
