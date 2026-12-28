"""Evidence ledger and audit log. Both are append-only, enforced by the database itself."""

import sqlalchemy as sa
from alembic import op

from trusttrace.db.tables import UtcTime

revision = "0002"
down_revision = "0001"

PROTECTED = ["ledger_entries", "audit_log"]


def upgrade():
    op.create_table(
        "ledger_entries",
        sa.Column("seq", sa.Integer, autoincrement=False, nullable=False), sa.Column("recorded_at", sa.Text, nullable=False),
        sa.Column("payload", sa.JSON, nullable=False), sa.Column("previous", sa.Text, nullable=False),
        sa.Column("hash", sa.Text, nullable=False), sa.PrimaryKeyConstraint("seq", name="pk_ledger_entries"),
        sa.UniqueConstraint("previous", name="uq_ledger_entries_previous"),
        sa.UniqueConstraint("hash", name="uq_ledger_entries_hash"))
    op.create_table(
        "audit_log",
        sa.Column("id", sa.Integer, nullable=False), sa.Column("at", UtcTime, nullable=False),
        *(sa.Column(c, sa.Text, nullable=False) for c in ("actor", "action", "target", "outcome")),
        sa.Column("detail", sa.JSON, nullable=False), sa.PrimaryKeyConstraint("id", name="pk_audit_log"))
    op.create_index("ix_audit_log_actor", "audit_log", ["actor", "action", "at"])

    if op.get_bind().dialect.name == "postgresql":
        op.execute("""CREATE FUNCTION refuse_change() RETURNS trigger LANGUAGE plpgsql AS
                      $$ BEGIN RAISE EXCEPTION 'this table is append-only'; END $$""")
        for table in PROTECTED:
            op.execute(f"CREATE TRIGGER {table}_rows BEFORE UPDATE OR DELETE ON {table} "
                       "FOR EACH ROW EXECUTE FUNCTION refuse_change()")
            op.execute(f"CREATE TRIGGER {table}_truncate BEFORE TRUNCATE ON {table} "
                       "FOR EACH STATEMENT EXECUTE FUNCTION refuse_change()")
    else:
        for table in PROTECTED:
            for change in ("UPDATE", "DELETE"):
                op.execute(f"CREATE TRIGGER {table}_{change.lower()} BEFORE {change} ON {table} "
                           "BEGIN SELECT RAISE(ABORT, 'this table is append-only'); END")


def downgrade():
    for table in PROTECTED:
        op.drop_table(table)
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP FUNCTION refuse_change()")
