"""add hardware fields to consumption_readings

Revision ID: 3f7d92a1c6e5
Revises: 8a3f2c9e1b47
Create Date: 2026-09-01 07:15:00.000000

Fixes a real V8 gap, found during an explicit re-review of the previous
migration's assumptions: the hardware ingestion endpoint
(routes_hardware.py) could normalize a CONSUMER_METER sensor's unit
correctly but had nowhere honest to put the result — WaterReading, the
only table it wrote to, is never read by the NRW engine's billed-
consumption term (services/nrw_service.py, which queries ConsumptionReading
exclusively). This migration adds the same provenance/idempotency columns
to consumption_readings that 8a3f2c9e1b47 added to water_readings, so a
hardware-reported consumption reading can be routed to the table the NRW
calculation actually reads from.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '3f7d92a1c6e5'
down_revision: Union[str, Sequence[str], None] = '8a3f2c9e1b47'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('consumption_readings', sa.Column('sensor_id', sa.UUID(), nullable=True))
    op.add_column('consumption_readings', sa.Column('device_id', sa.UUID(), nullable=True))
    op.add_column('consumption_readings', sa.Column('client_reading_id', sa.String(length=100), nullable=True))
    op.add_column('consumption_readings', sa.Column('raw_value', sa.Float(), nullable=True))
    op.add_column('consumption_readings', sa.Column('raw_unit', sa.String(length=20), nullable=True))

    # Same lesson already learned and documented in 8a3f2c9e1b47: an enum
    # referenced by op.add_column (not op.create_table) must exist in
    # Postgres first, or "type does not exist" is raised. Unlike that
    # migration, this one does NOT create a new type — it reuses the
    # exact same 'reading_source' Postgres enum type 8a3f2c9e1b47 already
    # created for water_readings.source, since ReadingSource is one
    # Python enum representing one concept (how did this row enter the
    # system?) for both tables. checkfirst=True makes .create() a no-op
    # here since the type already exists — kept for defensive symmetry
    # with the other migration, not because it's expected to actually
    # create anything at this point in the migration chain.
    reading_source_enum = sa.Enum(
        'SIMULATED', 'CSV_IMPORT', 'DEVICE', 'MANUAL', name='reading_source'
    )
    reading_source_enum.create(op.get_bind(), checkfirst=True)
    op.add_column(
        'consumption_readings',
        sa.Column('source', reading_source_enum, nullable=False, server_default='MANUAL'),
    )
    op.alter_column('consumption_readings', 'source', server_default=None)

    op.create_foreign_key(
        'fk_consumption_readings_sensor_id', 'consumption_readings', 'sensors', ['sensor_id'], ['id'],
    )
    op.create_foreign_key(
        'fk_consumption_readings_device_id', 'consumption_readings', 'devices', ['device_id'], ['id'],
    )
    op.create_index(op.f('ix_consumption_readings_sensor_id'), 'consumption_readings', ['sensor_id'], unique=False)
    op.create_index(op.f('ix_consumption_readings_device_id'), 'consumption_readings', ['device_id'], unique=False)
    op.create_unique_constraint(
        'uq_consumption_readings_device_client_reading', 'consumption_readings', ['device_id', 'client_reading_id'],
    )


def downgrade() -> None:
    op.drop_constraint('uq_consumption_readings_device_client_reading', 'consumption_readings', type_='unique')
    op.drop_index(op.f('ix_consumption_readings_device_id'), table_name='consumption_readings')
    op.drop_index(op.f('ix_consumption_readings_sensor_id'), table_name='consumption_readings')
    op.drop_constraint('fk_consumption_readings_device_id', 'consumption_readings', type_='foreignkey')
    op.drop_constraint('fk_consumption_readings_sensor_id', 'consumption_readings', type_='foreignkey')
    op.drop_column('consumption_readings', 'source')
    op.drop_column('consumption_readings', 'raw_unit')
    op.drop_column('consumption_readings', 'raw_value')
    op.drop_column('consumption_readings', 'client_reading_id')
    op.drop_column('consumption_readings', 'device_id')
    op.drop_column('consumption_readings', 'sensor_id')

    # Deliberately does NOT drop the 'reading_source' enum type — it's
    # shared with water_readings.source (created by, and still owned by,
    # migration 8a3f2c9e1b47), which remains in place after this
    # downgrade. Dropping a type still referenced by another table's
    # column would fail loudly anyway, but the real reason is ownership:
    # this migration only ever reused that type, never created it.
