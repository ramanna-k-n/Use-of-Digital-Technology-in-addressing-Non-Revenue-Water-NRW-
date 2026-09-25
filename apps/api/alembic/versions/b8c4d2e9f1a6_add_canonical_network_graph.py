"""add canonical network graph and sensor mappings

Revision ID: b8c4d2e9f1a6
Revises: 8a3f2c9e1b47
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "b8c4d2e9f1a6"
down_revision: Union[str, Sequence[str], None] = "a2b3c4d5e6f7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("water_networks", sa.Column("id", sa.UUID(), nullable=False), sa.Column("zone_id", sa.UUID(), nullable=False), sa.Column("name", sa.String(255), nullable=False), sa.Column("description", sa.Text(), nullable=True), sa.Column("version", sa.Integer(), nullable=False, server_default="1"), sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False), sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False), sa.ForeignKeyConstraint(["zone_id"], ["water_zones.id"]), sa.PrimaryKeyConstraint("id"), sa.UniqueConstraint("zone_id"))
    op.create_index("ix_water_networks_zone_id", "water_networks", ["zone_id"])
    op.create_table("network_nodes", sa.Column("id", sa.String(100), nullable=False), sa.Column("network_id", sa.UUID(), nullable=False), sa.Column("node_type", sa.String(40), nullable=False), sa.Column("name", sa.String(255), nullable=False), sa.Column("x", sa.Float(), nullable=False), sa.Column("y", sa.Float(), nullable=False), sa.Column("z", sa.Float(), nullable=False), sa.Column("elevation_m", sa.Float(), nullable=True), sa.Column("configuration", sa.JSON(), nullable=True), sa.Column("state", sa.JSON(), nullable=True), sa.ForeignKeyConstraint(["network_id"], ["water_networks.id"], ondelete="CASCADE"), sa.PrimaryKeyConstraint("id"))
    op.create_index("ix_network_nodes_network_id", "network_nodes", ["network_id"])
    op.create_table("network_links", sa.Column("id", sa.String(100), nullable=False), sa.Column("network_id", sa.UUID(), nullable=False), sa.Column("link_type", sa.String(40), nullable=False), sa.Column("name", sa.String(255), nullable=False), sa.Column("from_node_id", sa.String(100), nullable=False), sa.Column("to_node_id", sa.String(100), nullable=False), sa.Column("length_m", sa.Float(), nullable=True), sa.Column("diameter_mm", sa.Float(), nullable=True), sa.Column("material", sa.String(80), nullable=True), sa.Column("configuration", sa.JSON(), nullable=True), sa.Column("state", sa.JSON(), nullable=True), sa.ForeignKeyConstraint(["from_node_id"], ["network_nodes.id"]), sa.ForeignKeyConstraint(["network_id"], ["water_networks.id"], ondelete="CASCADE"), sa.ForeignKeyConstraint(["to_node_id"], ["network_nodes.id"]), sa.PrimaryKeyConstraint("id"))
    op.create_index("ix_network_links_network_id", "network_links", ["network_id"])
    op.create_table("sensor_mappings", sa.Column("id", sa.UUID(), nullable=False), sa.Column("sensor_id", sa.UUID(), nullable=False), sa.Column("network_id", sa.UUID(), nullable=False), sa.Column("component_id", sa.String(100), nullable=True), sa.Column("node_id", sa.String(100), nullable=True), sa.Column("link_id", sa.String(100), nullable=True), sa.Column("device_id", sa.UUID(), nullable=True), sa.Column("hardware_pin", sa.String(30), nullable=True), sa.Column("measurement_type", sa.String(40), nullable=False), sa.Column("unit", sa.String(20), nullable=False), sa.ForeignKeyConstraint(["device_id"], ["devices.id"], ondelete="SET NULL"), sa.ForeignKeyConstraint(["link_id"], ["network_links.id"]), sa.ForeignKeyConstraint(["network_id"], ["water_networks.id"], ondelete="CASCADE"), sa.ForeignKeyConstraint(["node_id"], ["network_nodes.id"]), sa.ForeignKeyConstraint(["sensor_id"], ["sensors.id"], ondelete="CASCADE"), sa.PrimaryKeyConstraint("id"), sa.UniqueConstraint("sensor_id"))
    op.create_index("ix_sensor_mappings_sensor_id", "sensor_mappings", ["sensor_id"])
    op.create_index("ix_sensor_mappings_network_id", "sensor_mappings", ["network_id"])


def downgrade() -> None:
    op.drop_table("sensor_mappings")
    op.drop_index("ix_network_links_network_id", table_name="network_links")
    op.drop_table("network_links")
    op.drop_index("ix_network_nodes_network_id", table_name="network_nodes")
    op.drop_table("network_nodes")
    op.drop_index("ix_water_networks_zone_id", table_name="water_networks")
    op.drop_table("water_networks")
