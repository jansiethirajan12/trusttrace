"""Company snapshots: nodes, permissions, approvals, workflows and events."""

import sqlalchemy as sa
from alembic import op

from trusttrace.db.tables import UtcTime

revision = "0001"
down_revision = None

TABLES = ["events", "workflows", "dependencies", "approvals", "credentials", "delegations", "grants", "nodes", "snapshots"]


def col(name, kind=sa.Text, optional=False):
    return sa.Column(name, kind, nullable=optional)


def company_table(name, *columns, nodes=()):
    op.create_table(
        name,
        sa.Column("snapshot_id", sa.Integer, nullable=False), col("id"), col("position", sa.Integer), *columns,
        sa.PrimaryKeyConstraint("snapshot_id", "id", name=f"pk_{name}"),
        sa.ForeignKeyConstraint(["snapshot_id"], ["snapshots.id"], name=f"fk_{name}_snapshot_id"),
        *(sa.ForeignKeyConstraint(["snapshot_id", c], ["nodes.snapshot_id", "nodes.id"], name=f"fk_{name}_{c}")
          for c in nodes))


def upgrade():
    op.create_table(
        "snapshots", sa.Column("id", sa.Integer, nullable=False), col("label"), col("as_of", UtcTime),
        col("created_at", UtcTime), sa.PrimaryKeyConstraint("id", name="pk_snapshots"),
        sa.UniqueConstraint("label", name="uq_snapshots_label"))
    company_table(
        "nodes", col("type"), col("name"), col("created_at", UtcTime), col("owner", optional=True), col("purpose"),
        col("status"), col("registered", sa.Boolean), col("criticality", sa.Integer), col("data_class", optional=True),
        col("monitored", sa.Float), col("runs_as", optional=True), col("vendor", optional=True),
        col("retired_at", UtcTime, True), nodes=("owner", "runs_as", "vendor"))
    company_table("grants", col("principal"), col("resource"), col("action"), col("granted_at", UtcTime),
                  col("ended_at", UtcTime, True), col("basis"), nodes=("principal", "resource"))
    company_table("delegations", col("parent"), col("child"), col("mode"), col("created_at", UtcTime),
                  col("scope", sa.JSON), col("ended_at", UtcTime, True), col("status"), col("evidence", sa.JSON),
                  col("beyond_parent", sa.JSON), nodes=("parent", "child"))
    company_table("credentials", col("subject"), col("created_at", UtcTime), col("expires_at", UtcTime, True),
                  col("stored_in", optional=True), nodes=("subject", "stored_in"))
    company_table("approvals", col("subject"), col("approver"), col("scope", sa.JSON), col("granted_at", UtcTime),
                  col("expires_at", UtcTime, True), nodes=("subject",))
    company_table("dependencies", col("source"), col("target"), col("since", UtcTime), nodes=("source", "target"))
    company_table("workflows", col("name"), col("service"), col("steps", sa.JSON), col("documented", sa.Boolean),
                  nodes=("service",))
    company_table("events", col("ts", UtcTime), col("source"), col("type"), col("actor"), col("target"), col("action"),
                  col("credential", optional=True), col("trace", optional=True), col("success", sa.Boolean),
                  col("scope", sa.JSON))
    op.create_index("ix_events_actor", "events", ["snapshot_id", "actor"])


def downgrade():
    for name in TABLES:
        op.drop_table(name)
