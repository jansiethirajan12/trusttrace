"""Risk assessment: versions of the method, ratings, treatments and actions.

Written out in full, like the ones before: a migration must still do the same when the description has changed.
"""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"

TABLES = ["gov_actions", "gov_treatments", "gov_assessments", "gov_risk_methods"]


def upgrade():
    op.create_table(
        "gov_risk_methods",
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("version", sa.Integer, autoincrement=False, nullable=False),
        sa.Column("body", sa.JSON, nullable=False),
        sa.Column("made_by", sa.Text, nullable=False),
        sa.Column("reason", sa.Text, nullable=False),
        sa.Column("made_on", sa.Date, nullable=False),
        sa.ForeignKeyConstraint(["org"], ["organisations.id"], name="fk_gov_risk_methods_org"),
        sa.PrimaryKeyConstraint("org", "version", name="pk_gov_risk_methods"),
    )
    op.create_table(
        "gov_assessments",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("risk", sa.Text, nullable=False),
        sa.Column("method", sa.Integer, nullable=False),
        sa.Column("category", sa.Text, nullable=False),
        sa.Column("scenario", sa.Text, nullable=False),
        sa.Column("likelihood", sa.Integer, nullable=False),
        sa.Column("likelihood_reason", sa.Text, nullable=False),
        sa.Column("impacts", sa.JSON, nullable=False),
        sa.Column("impact_reason", sa.Text, nullable=False),
        sa.Column("controls", sa.JSON, nullable=False),
        sa.Column("inherent", sa.Text, nullable=False),
        sa.Column("residual", sa.Text, nullable=False),
        sa.Column("likelihood_after", sa.Integer, nullable=False),
        sa.Column("impact_after", sa.Integer, nullable=False),
        sa.Column("why", sa.JSON, nullable=False),
        sa.Column("person", sa.Text, nullable=False),
        sa.Column("day", sa.Date, nullable=False),
        sa.Column("decided_by", sa.Text, nullable=True),
        sa.Column("confirmed", sa.Boolean, nullable=True),
        sa.Column("decision_reason", sa.Text, nullable=True),
        sa.Column("decided_on", sa.Date, nullable=True),
        sa.CheckConstraint(
            "(decided_by IS NULL AND confirmed IS NULL AND decision_reason IS NULL AND decided_on IS NULL) OR "
            "(decided_by IS NOT NULL AND confirmed IS NOT NULL AND decision_reason IS NOT NULL AND decided_on IS NOT NULL)",
            name="ck_gov_assessments_complete",
        ),
        sa.CheckConstraint("decided_by IS NULL OR decided_by <> person", name="ck_gov_assessments_own_work"),
        sa.ForeignKeyConstraint(
            ["org", "decided_by"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_assessments_decided_by"
        ),
        sa.ForeignKeyConstraint(
            ["org", "method"], ["gov_risk_methods.org", "gov_risk_methods.version"], name="fk_gov_assessments_method"
        ),
        sa.ForeignKeyConstraint(["org", "person"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_assessments_person"),
        sa.ForeignKeyConstraint(["org", "risk"], ["gov_risk.org", "gov_risk.id"], name="fk_gov_assessments_risk"),
        sa.PrimaryKeyConstraint("id", name="pk_gov_assessments"),
        sa.UniqueConstraint("org", "id", "risk", name="uq_gov_assessments_risk"),
    )
    op.create_index(
        "one_waiting_assessment",
        "gov_assessments",
        ["org", "risk"],
        unique=True,
        sqlite_where=sa.text("decided_by IS NULL"),
        postgresql_where=sa.text("decided_by IS NULL"),
    )
    op.create_table(
        "gov_treatments",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("risk", sa.Text, nullable=False),
        sa.Column("assessment", sa.Integer, nullable=False),
        sa.Column("rating", sa.Text, nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("plan", sa.Text, nullable=False),
        sa.Column("until", sa.Date, nullable=True),
        sa.Column("proposed_by", sa.Text, nullable=False),
        sa.Column("proposed_on", sa.Date, nullable=False),
        sa.Column("decided_by", sa.Text, nullable=True),
        sa.Column("agreed", sa.Boolean, nullable=True),
        sa.Column("decision_reason", sa.Text, nullable=True),
        sa.Column("decided_on", sa.Date, nullable=True),
        sa.Column("ended_on", sa.Date, nullable=True),
        sa.Column("ended_because", sa.Text, nullable=True),
        sa.CheckConstraint("(kind = 'accept') = (until IS NOT NULL)", name="ck_gov_treatments_limited"),
        sa.CheckConstraint("kind IN ('reduce', 'avoid', 'transfer', 'accept')", name="ck_gov_treatments_kind"),
        sa.CheckConstraint(
            "(decided_by IS NULL AND agreed IS NULL AND decision_reason IS NULL AND decided_on IS NULL) OR "
            "(decided_by IS NOT NULL AND agreed IS NOT NULL AND decision_reason IS NOT NULL AND decided_on IS NOT NULL)",
            name="ck_gov_treatments_complete",
        ),
        sa.CheckConstraint("decided_by IS NULL OR decided_by <> proposed_by", name="ck_gov_treatments_own_work"),
        sa.ForeignKeyConstraint(
            ["org", "assessment", "risk"],
            ["gov_assessments.org", "gov_assessments.id", "gov_assessments.risk"],
            name="fk_gov_treatments_assessment",
        ),
        sa.ForeignKeyConstraint(
            ["org", "decided_by"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_treatments_decided_by"
        ),
        sa.ForeignKeyConstraint(
            ["org", "proposed_by"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_treatments_proposed_by"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_gov_treatments"),
        sa.UniqueConstraint("org", "id", name="uq_gov_treatments_org"),
    )
    op.create_index(
        "one_agreed_treatment",
        "gov_treatments",
        ["org", "risk"],
        unique=True,
        sqlite_where=sa.text("ended_on IS NULL AND agreed"),
        postgresql_where=sa.text("ended_on IS NULL AND agreed"),
    )
    op.create_index(
        "one_proposed_treatment",
        "gov_treatments",
        ["org", "risk"],
        unique=True,
        sqlite_where=sa.text("ended_on IS NULL AND agreed IS NULL"),
        postgresql_where=sa.text("ended_on IS NULL AND agreed IS NULL"),
    )
    op.create_table(
        "gov_actions",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("treatment", sa.Integer, nullable=False),
        sa.Column("what", sa.Text, nullable=False),
        sa.Column("owner", sa.Text, nullable=False),
        sa.Column("due", sa.Date, nullable=False),
        sa.Column("done_on", sa.Date, nullable=True),
        sa.Column("done_by", sa.Text, nullable=True),
        sa.Column("note", sa.Text, nullable=True),
        sa.Column("evidence", sa.Text, nullable=True),
        sa.Column("rated_then", sa.Integer, nullable=True),
        sa.CheckConstraint(
            "(done_on IS NULL) = (done_by IS NULL) AND (done_on IS NULL) = (note IS NULL)", name="ck_gov_actions_complete"
        ),
        sa.ForeignKeyConstraint(["org", "done_by"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_actions_done_by"),
        sa.ForeignKeyConstraint(["org", "evidence"], ["gov_evidence.org", "gov_evidence.id"], name="fk_gov_actions_evidence"),
        sa.ForeignKeyConstraint(["org", "owner"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_actions_owner"),
        sa.ForeignKeyConstraint(
            ["org", "treatment"], ["gov_treatments.org", "gov_treatments.id"], name="fk_gov_actions_treatment"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_gov_actions"),
    )
    op.add_column("gov_risk", sa.Column("source", sa.Text, nullable=True))
    op.add_column("gov_risk", sa.Column("accepted_until", sa.Date, nullable=True))
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            "CREATE TRIGGER gov_risk_methods_rows BEFORE UPDATE OR DELETE ON gov_risk_methods "
            "FOR EACH ROW EXECUTE FUNCTION refuse_change()"
        )
        op.execute(
            "CREATE TRIGGER gov_risk_methods_truncate BEFORE TRUNCATE ON gov_risk_methods "
            "FOR EACH STATEMENT EXECUTE FUNCTION refuse_change()"
        )
    else:
        for change in ("UPDATE", "DELETE"):
            op.execute(
                f"CREATE TRIGGER gov_risk_methods_{change.lower()} BEFORE {change} ON gov_risk_methods "
                "BEGIN SELECT RAISE(ABORT, 'this table is append-only'); END"
            )


def downgrade():
    for table in TABLES:
        op.drop_table(table)
    op.drop_column("gov_risk", "accepted_until")
    op.drop_column("gov_risk", "source")
