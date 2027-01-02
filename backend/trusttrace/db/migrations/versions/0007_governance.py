"""Governance records: what the bank has, who is responsible, what can go wrong, and what shows that it is under control.

Written out in full instead of using the description in governance/model.py: a migration must still do the same
when that one has changed.
"""

import sqlalchemy as sa
from alembic import op

from trusttrace.db.tables import UtcTime

revision = "0007"
down_revision = "0006"

RELATION_TYPES = [
    ("uses", "identity", "application"),
    ("runs-as", "application", "identity"),
    ("works-for", "identity", "third-party"),
    ("supports", "application", "service"),
    ("needs", "application", "application"),
    ("provides", "third-party", "application"),
    ("changes", "project", "application"),
    ("introduces", "project", "identity"),
    ("involves", "project", "third-party"),
    ("affects", "risk", "application"),
    ("affects", "risk", "identity"),
    ("affects", "risk", "service"),
    ("affects", "risk", "third-party"),
    ("affects", "risk", "project"),
    ("mitigates", "control", "risk"),
    ("covers", "control", "application"),
    ("shows", "evidence", "control"),
    ("concerns", "issue", "control"),
    ("concerns", "issue", "application"),
    ("concerns", "issue", "risk"),
    ("departs-from", "exception", "control"),
    ("applies-to", "exception", "application"),
    ("leaves-open", "exception", "risk"),
    ("compensated-by", "exception", "control"),
]
STATUSES = {
    "identity": ["active", "suspended", "left", "retired"],
    "application": [
        "proposed",
        "under-assessment",
        "approved",
        "in-development",
        "testing",
        "production",
        "under-review",
        "retiring",
        "retired",
    ],
    "service": ["active", "retired"],
    "third-party": ["proposed", "active", "ended"],
    "project": [
        "initiation",
        "screening",
        "materiality",
        "risk-assessment",
        "application-impact",
        "access-impact",
        "security-assessment",
        "third-party-assessment",
        "control-impact",
        "approvals",
        "testing",
        "go-live",
        "review",
        "closed",
    ],
    "risk": ["identified", "assessed", "in-treatment", "accepted", "closed"],
    "control": ["proposed", "in-operation", "retired"],
    "evidence": ["requested", "submitted", "incomplete", "under-review", "accepted", "rejected"],
    "issue": ["open", "in-remediation", "awaiting-validation", "closed"],
    "exception": ["requested", "approved", "rejected", "closed"],
}
CATEGORIES = [
    "identity-and-access",
    "application-security",
    "infrastructure",
    "data-protection",
    "third-party",
    "cloud",
    "ai-and-automation",
    "change-and-project",
    "operational-resilience",
    "technology-dependency",
    "privileged-access",
    "control-effectiveness",
]
TABLES = [
    "gov_history",
    "gov_ownerships",
    "gov_links",
    "gov_exception",
    "gov_issue",
    "gov_evidence",
    "gov_control",
    "gov_risk",
    "gov_project",
    "gov_third_party",
    "gov_service",
    "gov_application",
    "gov_identity",
    "gov_records",
    "gov_relation_types",
    "organisations",
]


def listed(column: str, options: list[str]) -> str:
    return f"{column} IN ({', '.join(repr(o) for o in options)})"


def upgrade():
    op.create_table(
        "gov_relation_types",
        sa.Column("relation", sa.Text, nullable=False),
        sa.Column("source_kind", sa.Text, nullable=False),
        sa.Column("target_kind", sa.Text, nullable=False),
        sa.PrimaryKeyConstraint("relation", "source_kind", "target_kind", name="pk_gov_relation_types"),
    )
    op.create_table(
        "organisations",
        sa.Column("id", sa.Text, nullable=False),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("about", sa.Text, nullable=False),
        sa.Column("frozen_on", sa.Date, nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_organisations"),
    )
    op.create_table(
        "gov_records",
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("id", sa.Text, nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.CheckConstraint(
            " OR ".join(f"(kind = '{kind}' AND {listed('status', allowed)})" for kind, allowed in STATUSES.items()),
            name="ck_gov_records_status",
        ),
        sa.ForeignKeyConstraint(["org"], ["organisations.id"], name="fk_gov_records_org"),
        sa.PrimaryKeyConstraint("org", "id", name="pk_gov_records"),
        sa.UniqueConstraint("org", "id", "kind", name="uq_gov_records_kind"),
    )
    op.create_table(
        "gov_application",
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("id", sa.Text, nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("purpose", sa.Text, nullable=False),
        sa.Column("criticality", sa.Text, nullable=False),
        sa.Column("data_class", sa.Text, nullable=False),
        sa.Column("hosting", sa.Text, nullable=False),
        sa.CheckConstraint("criticality IN ('low', 'medium', 'high', 'critical')", name="ck_gov_application_criticality"),
        sa.CheckConstraint(
            "data_class IN ('public', 'internal', 'confidential', 'restricted')", name="ck_gov_application_data_class"
        ),
        sa.CheckConstraint(
            "hosting IN ('own-data-centre', 'private-cloud', 'public-cloud', 'vendor-hosted')",
            name="ck_gov_application_hosting",
        ),
        sa.CheckConstraint("kind = 'application'", name="ck_gov_application_kind"),
        sa.ForeignKeyConstraint(
            ["org", "id", "kind"], ["gov_records.org", "gov_records.id", "gov_records.kind"], name="fk_gov_application_record"
        ),
        sa.PrimaryKeyConstraint("org", "id", name="pk_gov_application"),
    )
    op.create_table(
        "gov_control",
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("id", sa.Text, nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("objective", sa.Text, nullable=False),
        sa.Column("nature", sa.Text, nullable=False),
        sa.Column("frequency", sa.Text, nullable=False),
        sa.Column("evidence_needed", sa.Text, nullable=False),
        sa.CheckConstraint(
            "frequency IN ('continuous', 'daily', 'weekly', 'monthly', 'quarterly', 'yearly', 'per-event')",
            name="ck_gov_control_frequency",
        ),
        sa.CheckConstraint("kind = 'control'", name="ck_gov_control_kind"),
        sa.CheckConstraint("nature IN ('preventive', 'detective', 'corrective')", name="ck_gov_control_nature"),
        sa.ForeignKeyConstraint(
            ["org", "id", "kind"], ["gov_records.org", "gov_records.id", "gov_records.kind"], name="fk_gov_control_record"
        ),
        sa.PrimaryKeyConstraint("org", "id", name="pk_gov_control"),
    )
    op.create_table(
        "gov_evidence",
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("id", sa.Text, nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("period_start", sa.Date, nullable=True),
        sa.Column("period_end", sa.Date, nullable=True),
        sa.Column("valid_until", sa.Date, nullable=True),
        sa.Column("remark", sa.Text, nullable=True),
        sa.CheckConstraint("kind = 'evidence'", name="ck_gov_evidence_kind"),
        sa.ForeignKeyConstraint(
            ["org", "id", "kind"], ["gov_records.org", "gov_records.id", "gov_records.kind"], name="fk_gov_evidence_record"
        ),
        sa.PrimaryKeyConstraint("org", "id", name="pk_gov_evidence"),
    )
    op.create_table(
        "gov_history",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("record", sa.Text, nullable=False),
        sa.Column("other", sa.Text, nullable=True),
        sa.Column("at", UtcTime(), nullable=False),
        sa.Column("by", sa.Text, nullable=False),
        sa.Column("action", sa.Text, nullable=False),
        sa.Column("reason", sa.Text, nullable=False),
        sa.Column("before", sa.JSON, nullable=False),
        sa.Column("after", sa.JSON, nullable=False),
        sa.ForeignKeyConstraint(["org", "record"], ["gov_records.org", "gov_records.id"], name="fk_gov_history_record"),
        sa.PrimaryKeyConstraint("id", name="pk_gov_history"),
    )
    op.create_index("ix_gov_history_record", "gov_history", ["org", "record"], unique=False)
    op.create_table(
        "gov_identity",
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("id", sa.Text, nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("type", sa.Text, nullable=False),
        sa.Column("department", sa.Text, nullable=True),
        sa.Column("purpose", sa.Text, nullable=False),
        sa.Column("privileged", sa.Boolean, nullable=False),
        sa.CheckConstraint("kind = 'identity'", name="ck_gov_identity_kind"),
        sa.CheckConstraint(
            "type IN ('employee', 'contractor', 'third-party', 'service-account', 'application', 'api', 'machine', 'ai-agent')",
            name="ck_gov_identity_type",
        ),
        sa.ForeignKeyConstraint(
            ["org", "id", "kind"], ["gov_records.org", "gov_records.id", "gov_records.kind"], name="fk_gov_identity_record"
        ),
        sa.PrimaryKeyConstraint("org", "id", name="pk_gov_identity"),
    )
    op.create_table(
        "gov_issue",
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("id", sa.Text, nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("severity", sa.Text, nullable=False),
        sa.Column("cause", sa.Text, nullable=True),
        sa.Column("due", sa.Date, nullable=True),
        sa.CheckConstraint("kind = 'issue'", name="ck_gov_issue_kind"),
        sa.CheckConstraint("severity IN ('low', 'medium', 'high', 'critical')", name="ck_gov_issue_severity"),
        sa.ForeignKeyConstraint(
            ["org", "id", "kind"], ["gov_records.org", "gov_records.id", "gov_records.kind"], name="fk_gov_issue_record"
        ),
        sa.PrimaryKeyConstraint("org", "id", name="pk_gov_issue"),
    )
    op.create_table(
        "gov_links",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("relation", sa.Text, nullable=False),
        sa.Column("source", sa.Text, nullable=False),
        sa.Column("source_kind", sa.Text, nullable=False),
        sa.Column("target", sa.Text, nullable=False),
        sa.Column("target_kind", sa.Text, nullable=False),
        sa.Column("basis", sa.Text, nullable=False),
        sa.Column("since", sa.Date, nullable=False),
        sa.Column("until", sa.Date, nullable=True),
        sa.Column("note", sa.Text, nullable=False),
        sa.CheckConstraint("basis IN ('declared', 'observed', 'inferred')", name="ck_gov_links_basis"),
        sa.CheckConstraint("source <> target", name="ck_gov_links_itself"),
        sa.CheckConstraint("until IS NULL OR until >= since", name="ck_gov_links_period"),
        sa.ForeignKeyConstraint(
            ["org", "source", "source_kind"],
            ["gov_records.org", "gov_records.id", "gov_records.kind"],
            name="fk_gov_links_source",
        ),
        sa.ForeignKeyConstraint(
            ["org", "target", "target_kind"],
            ["gov_records.org", "gov_records.id", "gov_records.kind"],
            name="fk_gov_links_target",
        ),
        sa.ForeignKeyConstraint(
            ["relation", "source_kind", "target_kind"],
            ["gov_relation_types.relation", "gov_relation_types.source_kind", "gov_relation_types.target_kind"],
            name="fk_gov_links_relation",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_gov_links"),
    )
    op.create_index(
        "uq_gov_links_current",
        "gov_links",
        ["org", "relation", "source", "target"],
        unique=True,
        postgresql_where=sa.text("until IS NULL"),
        sqlite_where=sa.text("until IS NULL"),
    )
    op.create_table(
        "gov_project",
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("id", sa.Text, nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("summary", sa.Text, nullable=False),
        sa.Column("go_live", sa.Date, nullable=True),
        sa.CheckConstraint("kind = 'project'", name="ck_gov_project_kind"),
        sa.ForeignKeyConstraint(
            ["org", "id", "kind"], ["gov_records.org", "gov_records.id", "gov_records.kind"], name="fk_gov_project_record"
        ),
        sa.PrimaryKeyConstraint("org", "id", name="pk_gov_project"),
    )
    op.create_table(
        "gov_risk",
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("id", sa.Text, nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("category", sa.Text, nullable=False),
        sa.Column("cause", sa.Text, nullable=False),
        sa.Column("event", sa.Text, nullable=False),
        sa.Column("impact", sa.Text, nullable=False),
        sa.CheckConstraint(listed("category", CATEGORIES), name="ck_gov_risk_category"),
        sa.CheckConstraint("kind = 'risk'", name="ck_gov_risk_kind"),
        sa.ForeignKeyConstraint(
            ["org", "id", "kind"], ["gov_records.org", "gov_records.id", "gov_records.kind"], name="fk_gov_risk_record"
        ),
        sa.PrimaryKeyConstraint("org", "id", name="pk_gov_risk"),
    )
    op.create_table(
        "gov_service",
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("id", sa.Text, nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("criticality", sa.Text, nullable=False),
        sa.CheckConstraint("criticality IN ('low', 'medium', 'high', 'critical')", name="ck_gov_service_criticality"),
        sa.CheckConstraint("kind = 'service'", name="ck_gov_service_kind"),
        sa.ForeignKeyConstraint(
            ["org", "id", "kind"], ["gov_records.org", "gov_records.id", "gov_records.kind"], name="fk_gov_service_record"
        ),
        sa.PrimaryKeyConstraint("org", "id", name="pk_gov_service"),
    )
    op.create_table(
        "gov_third_party",
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("id", sa.Text, nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("service", sa.Text, nullable=False),
        sa.Column("criticality", sa.Text, nullable=False),
        sa.CheckConstraint("criticality IN ('low', 'medium', 'high', 'critical')", name="ck_gov_third_party_criticality"),
        sa.CheckConstraint("kind = 'third-party'", name="ck_gov_third_party_kind"),
        sa.ForeignKeyConstraint(
            ["org", "id", "kind"], ["gov_records.org", "gov_records.id", "gov_records.kind"], name="fk_gov_third_party_record"
        ),
        sa.PrimaryKeyConstraint("org", "id", name="pk_gov_third_party"),
    )
    op.create_table(
        "gov_exception",
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("id", sa.Text, nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("justification", sa.Text, nullable=False),
        sa.Column("expires", sa.Date, nullable=False),
        sa.Column("requested_by", sa.Text, nullable=False),
        sa.Column("approved_by", sa.Text, nullable=True),
        sa.CheckConstraint("kind = 'exception'", name="ck_gov_exception_kind"),
        sa.CheckConstraint("approved_by IS NULL OR approved_by <> requested_by", name="ck_gov_exception_self_approval"),
        sa.ForeignKeyConstraint(
            ["org", "approved_by"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_exception_approved_by"
        ),
        sa.ForeignKeyConstraint(
            ["org", "id", "kind"], ["gov_records.org", "gov_records.id", "gov_records.kind"], name="fk_gov_exception_record"
        ),
        sa.ForeignKeyConstraint(
            ["org", "requested_by"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_exception_requested_by"
        ),
        sa.PrimaryKeyConstraint("org", "id", name="pk_gov_exception"),
    )
    op.create_table(
        "gov_ownerships",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("record", sa.Text, nullable=False),
        sa.Column("role", sa.Text, nullable=False),
        sa.Column("owner", sa.Text, nullable=False),
        sa.Column("since", sa.Date, nullable=False),
        sa.Column("until", sa.Date, nullable=True),
        sa.Column("reason", sa.Text, nullable=False),
        sa.Column("approved_by", sa.Text, nullable=True),
        sa.CheckConstraint("approved_by IS NULL OR approved_by <> owner", name="ck_gov_ownerships_self_approval"),
        sa.CheckConstraint("until IS NULL OR until > since", name="ck_gov_ownerships_period"),
        sa.ForeignKeyConstraint(
            ["org", "approved_by"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_ownerships_approved_by"
        ),
        sa.ForeignKeyConstraint(["org", "owner"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_ownerships_owner"),
        sa.ForeignKeyConstraint(["org", "record"], ["gov_records.org", "gov_records.id"], name="fk_gov_ownerships_record"),
        sa.PrimaryKeyConstraint("id", name="pk_gov_ownerships"),
        sa.UniqueConstraint("org", "record", "role", "since", name="uq_gov_ownerships_start"),
    )
    op.create_index(
        "uq_gov_ownerships_current",
        "gov_ownerships",
        ["org", "record", "role"],
        unique=True,
        postgresql_where=sa.text("until IS NULL"),
        sqlite_where=sa.text("until IS NULL"),
    )
    op.bulk_insert(
        sa.table("gov_relation_types", *(sa.column(c) for c in ("relation", "source_kind", "target_kind"))),
        [dict(zip(("relation", "source_kind", "target_kind"), row, strict=True)) for row in RELATION_TYPES],
    )
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            "CREATE TRIGGER gov_history_rows BEFORE UPDATE OR DELETE ON gov_history "
            "FOR EACH ROW EXECUTE FUNCTION refuse_change()"
        )
        op.execute(
            "CREATE TRIGGER gov_history_truncate BEFORE TRUNCATE ON gov_history "
            "FOR EACH STATEMENT EXECUTE FUNCTION refuse_change()"
        )
    else:
        for change in ("UPDATE", "DELETE"):
            op.execute(
                f"CREATE TRIGGER gov_history_{change.lower()} BEFORE {change} ON gov_history "
                "BEGIN SELECT RAISE(ABORT, 'this table is append-only'); END"
            )


def downgrade():
    for table in TABLES:
        op.drop_table(table)
