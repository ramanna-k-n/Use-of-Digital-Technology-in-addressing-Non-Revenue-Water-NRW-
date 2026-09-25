"""add organization status and assigned zone to users

Revision ID: a2b3c4d5e6f7
Revises: 9c1e4b8d2f03
Create Date: 2026-09-24 18:00:00.000000

Adds OPERATOR to user_role enum, creates user_status enum, and adds
organization, status, assigned_zone_id, and password reset fields to users table.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = 'a2b3c4d5e6f7'
down_revision: Union[str, Sequence[str], None] = '9c1e4b8d2f03'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add OPERATOR to user_role enum in postgres
    # In PostgreSQL, commit is needed before new enum value can be used if in same tx,
    # but here we just append the value.
    op.execute("ALTER TYPE user_role ADD VALUE IF NOT EXISTS 'OPERATOR'")

    # 2. Create user_status enum
    user_status = postgresql.ENUM('PENDING', 'ACTIVE', 'SUSPENDED', name='user_status')
    user_status.create(op.get_bind(), checkfirst=True)

    # 3. Add columns to users table
    op.add_column('users', sa.Column('organization', sa.String(length=255), nullable=True))
    op.add_column(
        'users',
        sa.Column(
            'status',
            sa.Enum('PENDING', 'ACTIVE', 'SUSPENDED', name='user_status'),
            nullable=False,
            server_default='ACTIVE',
        ),
    )
    op.add_column('users', sa.Column('assigned_zone_id', sa.UUID(), nullable=True))
    op.add_column('users', sa.Column('reset_token', sa.String(length=255), nullable=True))
    op.add_column('users', sa.Column('reset_token_expires_at', sa.DateTime(timezone=True), nullable=True))

    op.create_index(op.f('ix_users_reset_token'), 'users', ['reset_token'], unique=False)
    op.create_foreign_key(
        op.f('fk_users_assigned_zone_id_water_zones'),
        'users',
        'water_zones',
        ['assigned_zone_id'],
        ['id'],
        ondelete='SET NULL',
    )


def downgrade() -> None:
    op.drop_constraint(op.f('fk_users_assigned_zone_id_water_zones'), 'users', type_='foreignkey')
    op.drop_index(op.f('ix_users_reset_token'), table_name='users')
    op.drop_column('users', 'reset_token_expires_at')
    op.drop_column('users', 'reset_token')
    op.drop_column('users', 'assigned_zone_id')
    op.drop_column('users', 'status')
    op.drop_column('users', 'organization')
    op.execute("DROP TYPE IF EXISTS user_status")
