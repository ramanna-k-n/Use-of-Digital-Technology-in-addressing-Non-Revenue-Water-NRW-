"""add consecutive_clean_readings to sensors

Revision ID: 9c1e4b8d2f03
Revises: 3f7d92a1c6e5
Create Date: 2026-09-01 07:35:00.000000

Fixes a real design gap found during review: the original fault-recovery
logic cleared Sensor.is_faulted on the very next clean reading after any
bad one, so a sensor with a genuinely intermittent fault (e.g. a loose
wire making sporadic contact) would flap true/false/true/false on every
alternating reading rather than staying flagged as faulted. See
models/sensor.py and services/hardware_service.py for the full reasoning.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '9c1e4b8d2f03'
down_revision: Union[str, Sequence[str], None] = '3f7d92a1c6e5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'sensors',
        sa.Column('consecutive_clean_readings', sa.Integer(), nullable=False, server_default='0'),
    )
    op.alter_column('sensors', 'consecutive_clean_readings', server_default=None)


def downgrade() -> None:
    op.drop_column('sensors', 'consecutive_clean_readings')
