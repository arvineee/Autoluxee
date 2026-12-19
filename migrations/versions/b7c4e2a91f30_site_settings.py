"""Add database-backed site settings.

Revision ID: b7c4e2a91f30
Revises: 9d6a29edaa32
"""
from alembic import op
import sqlalchemy as sa

revision = "b7c4e2a91f30"
down_revision = "9d6a29edaa32"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "site_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("key", sa.String(length=80), nullable=False),
        sa.Column("value", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key"),
    )
    op.create_index("ix_site_settings_key", "site_settings", ["key"], unique=True)


def downgrade():
    op.drop_index("ix_site_settings_key", table_name="site_settings")
    op.drop_table("site_settings")
