"""add devices table, hardware ingestion fields, sensor fault tracking

Revision ID: 8a3f2c9e1b47
Revises: d715256c5de5
Create Date: 2026-08-30 06:10:00.000000

V8 — hardware/IoT integration module. Adds:
  - devices table (IoT gateway credentials, one row per registered device)
  - water_readings: device_id / client_reading_id (idempotency) / raw_value /
    raw_unit / source / data_quality_flag
  - sensors: is_faulted / last_fault_reason / last_fault_at

Same non-empty-table caution as d715256c5de5: every NOT NULL column added
to a table that may already have rows gets a server_default first (so
existing rows get a safe, explicit value) and the default is then
dropped, so new application-level inserts are required to set it
explicitly going forward rather than silently relying on a database
default forever.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '8a3f2c9e1b47'
down_revision: Union[str, Sequence[str], None] = 'd715256c5de5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'devices',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('device_id', sa.String(length=100), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('zone_id', sa.UUID(), nullable=False),
        sa.Column('manufacturer', sa.String(length=100), nullable=True),
        sa.Column('model', sa.String(length=100), nullable=True),
        sa.Column('firmware_version', sa.String(length=50), nullable=True),
        sa.Column('protocol', sa.Enum('HTTPS', 'MQTT', 'INDUSTRIAL', name='device_protocol'), nullable=False),
        sa.Column('status', sa.Enum('ACTIVE', 'REVOKED', name='device_status'), nullable=False),
        sa.Column('api_key_hash', sa.String(length=64), nullable=False),
        sa.Column('last_heartbeat_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['zone_id'], ['water_zones.id'], ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_devices_device_id'), 'devices', ['device_id'], unique=True)
    op.create_index(op.f('ix_devices_zone_id'), 'devices', ['zone_id'], unique=False)

    # --- sensors: fault tracking (see models/sensor.py docstring) ---
    op.add_column('sensors', sa.Column('is_faulted', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.alter_column('sensors', 'is_faulted', server_default=None)
    op.add_column('sensors', sa.Column('last_fault_reason', sa.Text(), nullable=True))
    op.add_column('sensors', sa.Column('last_fault_at', sa.DateTime(timezone=True), nullable=True))

    # --- water_readings: hardware ingestion provenance + idempotency ---
    op.add_column('water_readings', sa.Column('device_id', sa.UUID(), nullable=True))
    op.add_column('water_readings', sa.Column('client_reading_id', sa.String(length=100), nullable=True))
    op.add_column('water_readings', sa.Column('raw_value', sa.Float(), nullable=True))
    op.add_column('water_readings', sa.Column('raw_unit', sa.String(length=20), nullable=True))

    # Unlike op.create_table (which creates a referenced ENUM type inline
    # as part of the CREATE TABLE statement automatically), op.add_column
    # against an EXISTING table does NOT implicitly run CREATE TYPE first
    # — the enum has to be created explicitly or the ALTER TABLE fails
    # with "type does not exist". Caught by actually running this
    # migration against a live Postgres instance rather than trusting
    # that "it follows the same pattern as create_table" would be enough.
    reading_source_enum = sa.Enum('SIMULATED', 'CSV_IMPORT', 'DEVICE', 'MANUAL', name='reading_source')
    reading_source_enum.create(op.get_bind(), checkfirst=True)
    op.add_column(
        'water_readings',
        sa.Column('source', reading_source_enum, nullable=False, server_default='MANUAL'),
    )
    op.alter_column('water_readings', 'source', server_default=None)
    op.add_column('water_readings', sa.Column('data_quality_flag', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.alter_column('water_readings', 'data_quality_flag', server_default=None)

    op.create_foreign_key(
        'fk_water_readings_device_id', 'water_readings', 'devices', ['device_id'], ['id'],
    )
    op.create_index(op.f('ix_water_readings_device_id'), 'water_readings', ['device_id'], unique=False)
    op.create_unique_constraint(
        'uq_water_readings_device_client_reading', 'water_readings', ['device_id', 'client_reading_id'],
    )


def downgrade() -> None:
    op.drop_constraint('uq_water_readings_device_client_reading', 'water_readings', type_='unique')
    op.drop_index(op.f('ix_water_readings_device_id'), table_name='water_readings')
    op.drop_constraint('fk_water_readings_device_id', 'water_readings', type_='foreignkey')
    op.drop_column('water_readings', 'data_quality_flag')
    op.drop_column('water_readings', 'source')
    op.drop_column('water_readings', 'raw_unit')
    op.drop_column('water_readings', 'raw_value')
    op.drop_column('water_readings', 'client_reading_id')
    op.drop_column('water_readings', 'device_id')

    op.drop_column('sensors', 'last_fault_at')
    op.drop_column('sensors', 'last_fault_reason')
    op.drop_column('sensors', 'is_faulted')

    op.drop_index(op.f('ix_devices_zone_id'), table_name='devices')
    op.drop_index(op.f('ix_devices_device_id'), table_name='devices')
    op.drop_table('devices')

    sa.Enum(name='reading_source').drop(op.get_bind(), checkfirst=True)
    sa.Enum(name='device_status').drop(op.get_bind(), checkfirst=True)
    sa.Enum(name='device_protocol').drop(op.get_bind(), checkfirst=True)
