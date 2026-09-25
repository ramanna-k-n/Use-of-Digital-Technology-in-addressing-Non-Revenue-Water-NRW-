"""add persisted simulation control state

Revision ID: c1d5e8f2a7b4
Revises: b8c4d2e9f1a6
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "c1d5e8f2a7b4"
down_revision: Union[str, Sequence[str], None] = "b8c4d2e9f1a6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "simulation_runs",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("network_id", sa.UUID(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("scenario", sa.String(length=40), nullable=False),
        sa.Column("simulation_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("speed", sa.Float(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_step_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("leak_link_id", sa.String(length=100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["network_id"], ["water_networks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("network_id"),
    )
    op.create_index("ix_simulation_runs_network_id", "simulation_runs", ["network_id"])


def downgrade() -> None:
    op.drop_index("ix_simulation_runs_network_id", table_name="simulation_runs")
    op.drop_table("simulation_runs")
