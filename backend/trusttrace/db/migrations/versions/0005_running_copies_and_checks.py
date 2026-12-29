"""Running copies of agents, and protection of the source records: a hash per snapshot, and no edits after storing."""

import sqlalchemy as sa
from alembic import op

from trusttrace.db.tables import UtcTime

revision = "0005"
down_revision = "0004"

# Nodes are missing here: while a snapshot is stored, links between them are filled in with an update. The hash covers them
FROZEN = ["events", "grants", "delegations", "credentials", "approvals", "dependencies", "workflows", "projects",
          "agent_instances"]
NEW_COLUMNS = {"snapshots": ["content_hash"], "events": ["instance", "old_value"]}


def upgrade():
    op.create_table(
        "agent_instances",
        sa.Column("snapshot_id", sa.Integer, nullable=False), sa.Column("id", sa.Text, nullable=False),
        sa.Column("position", sa.Integer, nullable=False), sa.Column("agent", sa.Text, nullable=False),
        sa.Column("started_at", UtcTime, nullable=False), sa.Column("ended_at", UtcTime, nullable=True),
        sa.Column("host", sa.Text, nullable=False),
        sa.PrimaryKeyConstraint("snapshot_id", "id", name="pk_agent_instances"),
        sa.ForeignKeyConstraint(["snapshot_id"], ["snapshots.id"], name="fk_agent_instances_snapshot_id"),
        sa.ForeignKeyConstraint(["snapshot_id", "agent"], ["nodes.snapshot_id", "nodes.id"], name="fk_agent_instances_agent"))
    for table, columns in NEW_COLUMNS.items():
        for column in columns:
            op.add_column(table, sa.Column(column, sa.Text, nullable=True))
    postgres = op.get_bind().dialect.name == "postgresql"
    for table in FROZEN:
        if postgres:
            op.execute(f"CREATE TRIGGER {table}_rows BEFORE UPDATE OR DELETE ON {table} "
                       "FOR EACH ROW EXECUTE FUNCTION refuse_change()")
            op.execute(f"CREATE TRIGGER {table}_truncate BEFORE TRUNCATE ON {table} "
                       "FOR EACH STATEMENT EXECUTE FUNCTION refuse_change()")
        else:
            for change in ("UPDATE", "DELETE"):
                op.execute(f"CREATE TRIGGER {table}_{change.lower()} BEFORE {change} ON {table} "
                           "BEGIN SELECT RAISE(ABORT, 'this table is append-only'); END")


def downgrade():
    postgres = op.get_bind().dialect.name == "postgresql"
    for table in FROZEN:
        for name in (("rows", "truncate") if postgres else ("update", "delete")):
            op.execute(f"DROP TRIGGER {table}_{name}" + (f" ON {table}" if postgres else ""))
    op.drop_table("agent_instances")
    for table, columns in NEW_COLUMNS.items():
        for column in columns:
            op.drop_column(table, column)
