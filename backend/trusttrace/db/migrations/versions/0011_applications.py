"""Application governance: assessments, and requests that take effect only when others have agreed.

Written out in full, like the ones before: a migration must still do the same when the description has changed.
"""

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"

TABLES = ["gov_agreements", "gov_proposals", "gov_app_assessments"]


def upgrade():
    op.create_table(
        "gov_app_assessments",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("app", sa.Text, nullable=False),
        sa.Column("answers", sa.JSON, nullable=False),
        sa.Column("facts", sa.JSON, nullable=False),
        sa.Column("person", sa.Text, nullable=False),
        sa.Column("day", sa.Date, nullable=False),
        sa.Column("decided_by", sa.Text, nullable=True),
        sa.Column("confirmed", sa.Boolean, nullable=True),
        sa.Column("decision_reason", sa.Text, nullable=True),
        sa.Column("decided_on", sa.Date, nullable=True),
        sa.CheckConstraint(
            "(decided_by IS NULL AND confirmed IS NULL AND decision_reason IS NULL AND decided_on IS NULL) OR "
            "(decided_by IS NOT NULL AND confirmed IS NOT NULL AND decision_reason IS NOT NULL AND decided_on IS NOT "
            "NULL)",
            name="ck_gov_app_assessments_complete",
        ),
        sa.CheckConstraint("decided_by IS NULL OR decided_by <> person", name="ck_gov_app_assessments_own_work"),
        sa.ForeignKeyConstraint(
            ["org", "app"], ["gov_application.org", "gov_application.id"], name="fk_gov_app_assessments_app"
        ),
        sa.ForeignKeyConstraint(
            ["org", "decided_by"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_app_assessments_decided_by"
        ),
        sa.ForeignKeyConstraint(
            ["org", "person"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_app_assessments_person"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_gov_app_assessments"),
    )
    op.create_index(
        "one_waiting_app_assessment",
        "gov_app_assessments",
        ["org", "app"],
        unique=True,
        sqlite_where=sa.text("decided_by IS NULL"),
        postgresql_where=sa.text("decided_by IS NULL"),
    )
    op.create_table(
        "gov_proposals",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("record", sa.Text, nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("topic", sa.Text, nullable=False),
        sa.Column("value", sa.Text, nullable=True),
        sa.Column("before", sa.Text, nullable=True),
        sa.Column("person", sa.Text, nullable=False),
        sa.Column("day", sa.Date, nullable=False),
        sa.Column("reason", sa.Text, nullable=False),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("closed_on", sa.Date, nullable=True),
        sa.Column("affected", sa.JSON, nullable=False),
        sa.Column("rated_then", sa.Integer, nullable=True),
        sa.Column("tested_then", sa.Integer, nullable=True),
        sa.CheckConstraint("(status = 'open') = (closed_on IS NULL)", name="ck_gov_proposals_closed"),
        sa.CheckConstraint("kind IN ('move', 'change', 'transfer')", name="ck_gov_proposals_kind"),
        sa.CheckConstraint("status IN ('open', 'done', 'refused', 'withdrawn')", name="ck_gov_proposals_status"),
        sa.ForeignKeyConstraint(["org", "person"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_proposals_person"),
        sa.ForeignKeyConstraint(["org", "record"], ["gov_records.org", "gov_records.id"], name="fk_gov_proposals_record"),
        sa.PrimaryKeyConstraint("id", name="pk_gov_proposals"),
        sa.UniqueConstraint("org", "id", "person", name="uq_gov_proposals_person"),
    )
    op.create_index(
        "one_open_request",
        "gov_proposals",
        ["org", "record", "kind", "topic"],
        unique=True,
        sqlite_where=sa.text("status = 'open'"),
        postgresql_where=sa.text("status = 'open'"),
    )
    op.create_table(
        "gov_agreements",
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("request", sa.Integer, autoincrement=False, nullable=False),
        sa.Column("person", sa.Text, nullable=False),
        sa.Column("asked_by", sa.Text, nullable=False),
        sa.Column("agree", sa.Boolean, nullable=False),
        sa.Column("reason", sa.Text, nullable=False),
        sa.Column("day", sa.Date, nullable=False),
        sa.CheckConstraint("person <> asked_by", name="ck_gov_agreements_own_request"),
        sa.ForeignKeyConstraint(["org", "person"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_agreements_person"),
        sa.ForeignKeyConstraint(
            ["org", "request", "asked_by"],
            ["gov_proposals.org", "gov_proposals.id", "gov_proposals.person"],
            name="fk_gov_agreements_request",
        ),
        sa.PrimaryKeyConstraint("org", "request", "person", name="pk_gov_agreements"),
    )
    op.add_column("gov_application", sa.Column("technology", sa.Text, nullable=True))
    op.add_column("gov_application", sa.Column("supported_until", sa.Date, nullable=True))
    op.add_column("gov_application", sa.Column("retire_on", sa.Date, nullable=True))
    # Written by hand, because SQLite can add a column together with its rule, but not a rule alone
    op.execute(
        "ALTER TABLE gov_application ADD COLUMN recovery TEXT "
        "CONSTRAINT ck_gov_application_recovery CHECK (recovery IN ('4-hours', '1-day', '3-days', '1-week'))"
    )


def downgrade():
    for table in TABLES:
        op.drop_table(table)
    for column in ("recovery", "retire_on", "supported_until", "technology"):
        op.drop_column("gov_application", column)
