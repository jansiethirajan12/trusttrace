"""Finished experiments from the Research Lab. Append-only: a result that turned out badly cannot be made to disappear."""

import sqlalchemy as sa
from alembic import op

from trusttrace.db.tables import UtcTime

revision = "0006"
down_revision = "0005"


def upgrade():
    op.create_table(
        "experiments",
        sa.Column("id", sa.Integer, nullable=False), sa.Column("at", UtcTime, nullable=False),
        sa.Column("by", sa.Text, nullable=False), sa.Column("settings", sa.JSON, nullable=False),
        sa.Column("result", sa.JSON, nullable=False), sa.Column("fingerprint", sa.Text, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_experiments"))
    if op.get_bind().dialect.name == "postgresql":
        op.execute("CREATE TRIGGER experiments_rows BEFORE UPDATE OR DELETE ON experiments "
                   "FOR EACH ROW EXECUTE FUNCTION refuse_change()")
        op.execute("CREATE TRIGGER experiments_truncate BEFORE TRUNCATE ON experiments "
                   "FOR EACH STATEMENT EXECUTE FUNCTION refuse_change()")
    else:
        for change in ("UPDATE", "DELETE"):
            op.execute(f"CREATE TRIGGER experiments_{change.lower()} BEFORE {change} ON experiments "
                       "BEGIN SELECT RAISE(ABORT, 'this table is append-only'); END")


def downgrade():
    op.drop_table("experiments")
