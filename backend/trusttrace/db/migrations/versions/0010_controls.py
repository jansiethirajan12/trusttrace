"""Control assurance: tests of design and operation, evidence that is handed in and reviewed, and repairs.

Written out in full, like the ones before: a migration must still do the same when the description has changed.
"""

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"

TABLES = ["gov_test_evidence", "gov_submissions", "gov_fixes", "gov_control_tests"]
CATEGORIES = (
    "'identity-and-access', 'application-security', 'infrastructure', 'data-protection', 'third-party', "
    "'cloud', 'ai-and-automation', 'change-and-project', 'operational-resilience', 'technology-"
    "dependency', 'privileged-access', 'control-effectiveness'"
)


def upgrade():
    op.create_table(
        "gov_control_tests",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("control", sa.Text, nullable=False),
        sa.Column("aspect", sa.Text, nullable=False),
        sa.Column("way", sa.Text, nullable=False),
        sa.Column("procedure", sa.Text, nullable=False),
        sa.Column("finding", sa.Text, nullable=False),
        sa.Column("answers", sa.JSON, nullable=False),
        sa.Column("described", sa.JSON, nullable=False),
        sa.Column("period_start", sa.Date, nullable=True),
        sa.Column("period_end", sa.Date, nullable=True),
        sa.Column("population", sa.Integer, nullable=True),
        sa.Column("passed", sa.Integer, nullable=True),
        sa.Column("failed", sa.Integer, nullable=True),
        sa.Column("unknown", sa.Integer, nullable=True),
        sa.Column("needed", sa.Integer, nullable=True),
        sa.Column("person", sa.Text, nullable=False),
        sa.Column("day", sa.Date, nullable=False),
        sa.Column("issue", sa.Text, nullable=True),
        sa.Column("decided_by", sa.Text, nullable=True),
        sa.Column("confirmed", sa.Boolean, nullable=True),
        sa.Column("decision_reason", sa.Text, nullable=True),
        sa.Column("decided_on", sa.Date, nullable=True),
        sa.CheckConstraint(
            "(aspect = 'design' AND period_start IS NULL AND period_end IS NULL AND population IS NULL AND passed IS "
            "NULL AND failed IS NULL AND unknown IS NULL AND needed IS NULL) OR (aspect = 'operation' AND period_start"
            " <= period_end AND period_end <= day AND population IS NOT NULL AND passed IS NOT NULL AND failed IS NOT "
            "NULL AND unknown IS NOT NULL AND needed IS NOT NULL AND passed >= 0 AND failed >= 0 AND unknown >= 0 AND "
            "passed + failed + unknown BETWEEN 1 AND population AND period_start IS NOT NULL AND period_end IS NOT "
            "NULL)",
            name="ck_gov_control_tests_aspect",
        ),
        sa.CheckConstraint("way IN ('inspection', 'observation', 'repetition', 'inquiry')", name="ck_gov_control_tests_way"),
        sa.CheckConstraint(
            "(decided_by IS NULL AND confirmed IS NULL AND decision_reason IS NULL AND decided_on IS NULL) OR "
            "(decided_by IS NOT NULL AND confirmed IS NOT NULL AND decision_reason IS NOT NULL AND decided_on IS NOT "
            "NULL)",
            name="ck_gov_control_tests_complete",
        ),
        sa.CheckConstraint("decided_by IS NULL OR decided_by <> person", name="ck_gov_control_tests_own_work"),
        sa.ForeignKeyConstraint(["org", "control"], ["gov_control.org", "gov_control.id"], name="fk_gov_control_tests_control"),
        sa.ForeignKeyConstraint(
            ["org", "decided_by"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_control_tests_decided_by"
        ),
        sa.ForeignKeyConstraint(["org", "issue"], ["gov_issue.org", "gov_issue.id"], name="fk_gov_control_tests_issue"),
        sa.ForeignKeyConstraint(["org", "person"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_control_tests_person"),
        sa.PrimaryKeyConstraint("id", name="pk_gov_control_tests"),
        sa.UniqueConstraint("org", "id", name="uq_gov_control_tests_org"),
    )
    op.create_index(
        "one_waiting_test",
        "gov_control_tests",
        ["org", "control", "aspect"],
        unique=True,
        sqlite_where=sa.text("decided_by IS NULL"),
        postgresql_where=sa.text("decided_by IS NULL"),
    )
    op.create_table(
        "gov_fixes",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("issue", sa.Text, nullable=False),
        sa.Column("what", sa.Text, nullable=False),
        sa.Column("person", sa.Text, nullable=False),
        sa.Column("day", sa.Date, nullable=False),
        sa.Column("tests_then", sa.Integer, nullable=False),
        sa.ForeignKeyConstraint(["org", "issue"], ["gov_issue.org", "gov_issue.id"], name="fk_gov_fixes_issue"),
        sa.ForeignKeyConstraint(["org", "person"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_fixes_person"),
        sa.PrimaryKeyConstraint("id", name="pk_gov_fixes"),
    )
    op.create_table(
        "gov_submissions",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("evidence", sa.Text, nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("reference", sa.Text, nullable=True),
        sa.Column("file_name", sa.Text, nullable=True),
        sa.Column("sha256", sa.Text, nullable=True),
        sa.Column("file_size", sa.Integer, nullable=True),
        sa.Column("file", sa.LargeBinary, nullable=True),
        sa.Column("person", sa.Text, nullable=False),
        sa.Column("day", sa.Date, nullable=False),
        sa.Column("decided_by", sa.Text, nullable=True),
        sa.Column("outcome", sa.Text, nullable=True),
        sa.Column("remark", sa.Text, nullable=True),
        sa.Column("decided_on", sa.Date, nullable=True),
        sa.CheckConstraint("outcome IN ('accepted', 'incomplete', 'rejected')", name="ck_gov_submissions_outcome"),
        sa.CheckConstraint(
            "(decided_by IS NULL AND outcome IS NULL AND remark IS NULL AND decided_on IS NULL) OR (decided_by IS NOT "
            "NULL AND outcome IS NOT NULL AND remark IS NOT NULL AND decided_on IS NOT NULL)",
            name="ck_gov_submissions_complete",
        ),
        sa.CheckConstraint(
            "(file IS NULL) = (file_name IS NULL) AND (file IS NULL) = (sha256 IS NULL) AND (file IS NULL) = "
            "(file_size IS NULL)",
            name="ck_gov_submissions_file",
        ),
        sa.CheckConstraint("decided_by IS NULL OR decided_by <> person", name="ck_gov_submissions_own_work"),
        sa.CheckConstraint("reference IS NOT NULL OR file IS NOT NULL", name="ck_gov_submissions_something"),
        sa.ForeignKeyConstraint(
            ["org", "decided_by"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_submissions_decided_by"
        ),
        sa.ForeignKeyConstraint(
            ["org", "evidence"], ["gov_evidence.org", "gov_evidence.id"], name="fk_gov_submissions_evidence"
        ),
        sa.ForeignKeyConstraint(["org", "person"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_submissions_person"),
        sa.PrimaryKeyConstraint("id", name="pk_gov_submissions"),
    )
    op.create_index(
        "one_waiting_submission",
        "gov_submissions",
        ["org", "evidence"],
        unique=True,
        sqlite_where=sa.text("decided_by IS NULL"),
        postgresql_where=sa.text("decided_by IS NULL"),
    )
    op.create_table(
        "gov_test_evidence",
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("test", sa.Integer, autoincrement=False, nullable=False),
        sa.Column("evidence", sa.Text, nullable=False),
        sa.ForeignKeyConstraint(
            ["org", "evidence"], ["gov_evidence.org", "gov_evidence.id"], name="fk_gov_test_evidence_evidence"
        ),
        sa.ForeignKeyConstraint(
            ["org", "test"], ["gov_control_tests.org", "gov_control_tests.id"], name="fk_gov_test_evidence_test"
        ),
        sa.PrimaryKeyConstraint("org", "test", "evidence", name="pk_gov_test_evidence"),
    )
    op.add_column("gov_control", sa.Column("scope", sa.Text, nullable=True))
    op.add_column("gov_control", sa.Column("testing", sa.Text, nullable=True))
    op.add_column("gov_evidence", sa.Column("due", sa.Date, nullable=True))
    # Written by hand, because SQLite can add a column together with its rule, but not a rule alone
    op.execute(
        "ALTER TABLE gov_control ADD COLUMN category TEXT "
        f"CONSTRAINT ck_gov_control_category CHECK (category IN ({CATEGORIES}))"
    )


def downgrade():
    for table in TABLES:
        op.drop_table(table)
    op.drop_column("gov_evidence", "due")
    for column in ("category", "testing", "scope"):
        op.drop_column("gov_control", column)
