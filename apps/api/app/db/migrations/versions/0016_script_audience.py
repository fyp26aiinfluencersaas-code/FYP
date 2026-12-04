"""add scripts.audience for scripts started from a comment theme

Revision ID: 0016
Revises: 0015
"""

import sqlalchemy as sa
from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("scripts", sa.Column("audience", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("scripts", "audience")
