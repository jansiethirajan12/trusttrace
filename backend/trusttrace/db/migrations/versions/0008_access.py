"""Access governance: permissions, roles, requests with their decisions, limited access, reviews, and who a login is.

Written out in full, like the one before: a migration must still do the same when the description has changed.
"""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"

TABLES = [
    "gov_review_items",
    "gov_decisions",
    "gov_access",
    "gov_role_permissions",
    "gov_requests",
    "gov_passed",
    "gov_roles",
    "gov_permissions",
    "gov_members",
    "gov_reviews",
    "gov_conflicts",
]


def upgrade():
    op.create_table(
        "gov_conflicts",
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("id", sa.Text, nullable=False),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("first", sa.Text, nullable=False),
        sa.Column("second", sa.Text, nullable=False),
        sa.Column("why", sa.Text, nullable=False),
        sa.CheckConstraint("first <> second", name="ck_gov_conflicts_two_duties"),
        sa.ForeignKeyConstraint(["org"], ["organisations.id"], name="fk_gov_conflicts_org"),
        sa.PrimaryKeyConstraint("org", "id", name="pk_gov_conflicts"),
    )
    op.create_table(
        "gov_reviews",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("scope", sa.Text, nullable=False),
        sa.Column("due", sa.Date, nullable=False),
        sa.Column("opened_on", sa.Date, nullable=False),
        sa.Column("closed_on", sa.Date, nullable=True),
        sa.CheckConstraint("scope IN ('privileged', 'all')", name="ck_gov_reviews_scope"),
        sa.ForeignKeyConstraint(["org"], ["organisations.id"], name="fk_gov_reviews_org"),
        sa.PrimaryKeyConstraint("id", name="pk_gov_reviews"),
        sa.UniqueConstraint("org", "id", name="uq_gov_reviews_org"),
    )
    op.create_table(
        "gov_members",
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("username", sa.Text, nullable=False),
        sa.Column("person", sa.Text, nullable=True),
        sa.ForeignKeyConstraint(["org", "person"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_members_person"),
        sa.ForeignKeyConstraint(["org"], ["organisations.id"], name="fk_gov_members_org"),
        sa.ForeignKeyConstraint(["username"], ["users.username"], name="fk_gov_members_username"),
        sa.PrimaryKeyConstraint("org", "username", name="pk_gov_members"),
        sa.UniqueConstraint("org", "person", name="uq_gov_members_person"),
    )
    op.create_table(
        "gov_permissions",
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("id", sa.Text, nullable=False),
        sa.Column("app", sa.Text, nullable=False),
        sa.Column("label", sa.Text, nullable=False),
        sa.Column("privileged", sa.Boolean, nullable=False),
        sa.Column("duty", sa.Text, nullable=True),
        sa.ForeignKeyConstraint(["org", "app"], ["gov_application.org", "gov_application.id"], name="fk_gov_permissions_app"),
        sa.PrimaryKeyConstraint("org", "id", name="pk_gov_permissions"),
    )
    op.create_table(
        "gov_roles",
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("id", sa.Text, nullable=False),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("purpose", sa.Text, nullable=False),
        sa.Column("department", sa.Text, nullable=True),
        sa.Column("types", sa.JSON, nullable=False),
        sa.Column("owner", sa.Text, nullable=False),
        sa.ForeignKeyConstraint(["org", "owner"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_roles_owner"),
        sa.PrimaryKeyConstraint("org", "id", name="pk_gov_roles"),
    )
    op.create_table(
        "gov_passed",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("giver", sa.Text, nullable=False),
        sa.Column("receiver", sa.Text, nullable=False),
        sa.Column("permission", sa.Text, nullable=False),
        sa.Column("since", sa.Date, nullable=False),
        sa.Column("until", sa.Date, nullable=True),
        sa.Column("reason", sa.Text, nullable=False),
        sa.CheckConstraint("giver <> receiver", name="ck_gov_passed_itself"),
        sa.CheckConstraint("until IS NULL OR until >= since", name="ck_gov_passed_period"),
        sa.ForeignKeyConstraint(["org", "giver"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_passed_giver"),
        sa.ForeignKeyConstraint(
            ["org", "permission"], ["gov_permissions.org", "gov_permissions.id"], name="fk_gov_passed_permission"
        ),
        sa.ForeignKeyConstraint(["org", "receiver"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_passed_receiver"),
        sa.PrimaryKeyConstraint("id", name="pk_gov_passed"),
    )
    op.create_table(
        "gov_requests",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("identity", sa.Text, nullable=False),
        sa.Column("role", sa.Text, nullable=True),
        sa.Column("permission", sa.Text, nullable=True),
        sa.Column("basis", sa.Text, nullable=False),
        sa.Column("until", sa.Date, nullable=True),
        sa.Column("requested_by", sa.Text, nullable=False),
        sa.Column("reason", sa.Text, nullable=False),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("made_on", sa.Date, nullable=False),
        sa.CheckConstraint("basis = 'standing' OR until IS NOT NULL", name="ck_gov_requests_limited"),
        sa.CheckConstraint("basis IN ('standing', 'temporary', 'emergency')", name="ck_gov_requests_basis"),
        sa.CheckConstraint("status IN ('open', 'approved', 'rejected', 'withdrawn')", name="ck_gov_requests_status"),
        sa.CheckConstraint("(role IS NULL) <> (permission IS NULL)", name="ck_gov_requests_one_of_two"),
        sa.ForeignKeyConstraint(["org", "identity"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_requests_identity"),
        sa.ForeignKeyConstraint(
            ["org", "permission"], ["gov_permissions.org", "gov_permissions.id"], name="fk_gov_requests_permission"
        ),
        sa.ForeignKeyConstraint(
            ["org", "requested_by"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_requests_requested_by"
        ),
        sa.ForeignKeyConstraint(["org", "role"], ["gov_roles.org", "gov_roles.id"], name="fk_gov_requests_role"),
        sa.PrimaryKeyConstraint("id", name="pk_gov_requests"),
        sa.UniqueConstraint("org", "id", "identity", "requested_by", name="uq_gov_requests_people"),
    )
    op.create_table(
        "gov_role_permissions",
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("role", sa.Text, nullable=False),
        sa.Column("permission", sa.Text, nullable=False),
        sa.Column("included", sa.Boolean, nullable=False),
        sa.ForeignKeyConstraint(
            ["org", "permission"], ["gov_permissions.org", "gov_permissions.id"], name="fk_gov_role_permissions_permission"
        ),
        sa.ForeignKeyConstraint(["org", "role"], ["gov_roles.org", "gov_roles.id"], name="fk_gov_role_permissions_role"),
        sa.PrimaryKeyConstraint("org", "role", "permission", name="pk_gov_role_permissions"),
    )
    op.create_table(
        "gov_access",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("identity", sa.Text, nullable=False),
        sa.Column("role", sa.Text, nullable=True),
        sa.Column("permission", sa.Text, nullable=True),
        sa.Column("basis", sa.Text, nullable=False),
        sa.Column("since", sa.Date, nullable=False),
        sa.Column("until", sa.Date, nullable=True),
        sa.Column("reason", sa.Text, nullable=False),
        sa.Column("request", sa.Integer, nullable=True),
        sa.Column("approved_by", sa.Text, nullable=True),
        sa.Column("last_used", sa.Date, nullable=True),
        sa.CheckConstraint("basis = 'standing' OR until IS NOT NULL", name="ck_gov_access_limited"),
        sa.CheckConstraint("basis IN ('standing', 'temporary', 'emergency')", name="ck_gov_access_basis"),
        sa.CheckConstraint("(role IS NULL) <> (permission IS NULL)", name="ck_gov_access_one_of_two"),
        sa.CheckConstraint("approved_by IS NULL OR approved_by <> identity", name="ck_gov_access_self_approval"),
        sa.CheckConstraint("until IS NULL OR until >= since", name="ck_gov_access_period"),
        sa.ForeignKeyConstraint(
            ["org", "approved_by"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_access_approved_by"
        ),
        sa.ForeignKeyConstraint(["org", "identity"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_access_identity"),
        sa.ForeignKeyConstraint(
            ["org", "permission"], ["gov_permissions.org", "gov_permissions.id"], name="fk_gov_access_permission"
        ),
        sa.ForeignKeyConstraint(["org", "role"], ["gov_roles.org", "gov_roles.id"], name="fk_gov_access_role"),
        sa.ForeignKeyConstraint(["request"], ["gov_requests.id"], name="fk_gov_access_request"),
        sa.PrimaryKeyConstraint("id", name="pk_gov_access"),
        sa.UniqueConstraint("org", "id", "identity", name="uq_gov_access_identity"),
    )
    op.create_table(
        "gov_decisions",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("request", sa.Integer, nullable=False),
        sa.Column("identity", sa.Text, nullable=False),
        sa.Column("requested_by", sa.Text, nullable=False),
        sa.Column("step", sa.Text, nullable=False),
        sa.Column("person", sa.Text, nullable=False),
        sa.Column("approve", sa.Boolean, nullable=False),
        sa.Column("reason", sa.Text, nullable=False),
        sa.Column("day", sa.Date, nullable=False),
        sa.CheckConstraint("step IN ('owner', 'security')", name="ck_gov_decisions_step"),
        sa.CheckConstraint("person <> identity", name="ck_gov_decisions_own_access"),
        sa.CheckConstraint("person <> requested_by", name="ck_gov_decisions_own_request"),
        sa.ForeignKeyConstraint(["org", "person"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_decisions_person"),
        sa.ForeignKeyConstraint(
            ["org", "request", "identity", "requested_by"],
            ["gov_requests.org", "gov_requests.id", "gov_requests.identity", "gov_requests.requested_by"],
            name="fk_gov_decisions_request",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_gov_decisions"),
        sa.UniqueConstraint("org", "request", "person", name="uq_gov_decisions_person"),
        sa.UniqueConstraint("org", "request", "step", name="uq_gov_decisions_step"),
    )
    op.create_table(
        "gov_review_items",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("org", sa.Text, nullable=False),
        sa.Column("review", sa.Integer, nullable=False),
        sa.Column("access", sa.Integer, nullable=False),
        sa.Column("identity", sa.Text, nullable=False),
        sa.Column("person", sa.Text, nullable=True),
        sa.Column("keep", sa.Boolean, nullable=True),
        sa.Column("reason", sa.Text, nullable=True),
        sa.Column("day", sa.Date, nullable=True),
        sa.CheckConstraint(
            "(person IS NULL AND keep IS NULL AND reason IS NULL AND day IS NULL) OR "
            "(person IS NOT NULL AND keep IS NOT NULL AND reason IS NOT NULL AND day IS NOT NULL)",
            name="ck_gov_review_items_complete",
        ),
        sa.CheckConstraint("person IS NULL OR person <> identity", name="ck_gov_review_items_own_access"),
        sa.ForeignKeyConstraint(
            ["org", "access", "identity"],
            ["gov_access.org", "gov_access.id", "gov_access.identity"],
            name="fk_gov_review_items_access",
        ),
        sa.ForeignKeyConstraint(["org", "person"], ["gov_identity.org", "gov_identity.id"], name="fk_gov_review_items_person"),
        sa.ForeignKeyConstraint(["org", "review"], ["gov_reviews.org", "gov_reviews.id"], name="fk_gov_review_items_review"),
        sa.PrimaryKeyConstraint("id", name="pk_gov_review_items"),
        sa.UniqueConstraint("review", "access", name="uq_gov_review_items_access"),
    )
    op.bulk_insert(
        sa.table("gov_relation_types", *(sa.column(c) for c in ("relation", "source_kind", "target_kind"))),
        [{"relation": "reports-to", "source_kind": "identity", "target_kind": "identity"}],
    )
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            "CREATE TRIGGER gov_decisions_rows BEFORE UPDATE OR DELETE ON gov_decisions "
            "FOR EACH ROW EXECUTE FUNCTION refuse_change()"
        )
        op.execute(
            "CREATE TRIGGER gov_decisions_truncate BEFORE TRUNCATE ON gov_decisions "
            "FOR EACH STATEMENT EXECUTE FUNCTION refuse_change()"
        )
    else:
        for change in ("UPDATE", "DELETE"):
            op.execute(
                f"CREATE TRIGGER gov_decisions_{change.lower()} BEFORE {change} ON gov_decisions "
                "BEGIN SELECT RAISE(ABORT, 'this table is append-only'); END"
            )


def downgrade():
    for table in TABLES:
        op.drop_table(table)
    op.execute("DELETE FROM gov_links WHERE relation = 'reports-to'")
    op.execute("DELETE FROM gov_relation_types WHERE relation = 'reports-to'")
