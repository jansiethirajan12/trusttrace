"""Tables of access governance. The most important rules are checks of the database itself: nobody approves their own request or
reviews their own access, and limited access always has an end."""

from __future__ import annotations

import sqlalchemy as sa

from ...db.tables import metadata
from .model import BASES, REQUEST_STATES, STEPS


def _listed(column: str, options) -> str:
    return f"{column} IN ({', '.join(repr(o) for o in options)})"


def _texts(*names: str, empty: bool = False) -> list[sa.Column]:
    return [sa.Column(n, sa.Text, nullable=empty) for n in names]


def _person(table: str, column: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(["org", column], ["gov_identity.org", "gov_identity.id"], name=f"fk_{table}_{column}")


def _what(table: str) -> list:
    """Exactly one of role and permission, both from the same organisation."""
    return [
        sa.ForeignKeyConstraint(["org", "role"], ["gov_roles.org", "gov_roles.id"], name=f"fk_{table}_role"),
        sa.ForeignKeyConstraint(
            ["org", "permission"], ["gov_permissions.org", "gov_permissions.id"], name=f"fk_{table}_permission"
        ),
        sa.CheckConstraint("(role IS NULL) <> (permission IS NULL)", name="one_of_two"),
        sa.CheckConstraint(_listed("basis", BASES), name="basis"),
        sa.CheckConstraint("basis = 'standing' OR until IS NOT NULL", name="limited"),
    ]


permissions = sa.Table(
    "gov_permissions",
    metadata,
    sa.Column("org", sa.Text, primary_key=True),
    sa.Column("id", sa.Text, primary_key=True),
    *_texts("app", "label"),
    sa.Column("privileged", sa.Boolean, nullable=False),
    *_texts("duty", empty=True),
    sa.ForeignKeyConstraint(["org", "app"], ["gov_application.org", "gov_application.id"], name="fk_gov_permissions_app"),
)
roles = sa.Table(
    "gov_roles",
    metadata,
    sa.Column("org", sa.Text, primary_key=True),
    sa.Column("id", sa.Text, primary_key=True),
    *_texts("name", "purpose"),
    *_texts("department", empty=True),
    sa.Column("types", sa.JSON, nullable=False),
    *_texts("owner"),
    _person("gov_roles", "owner"),
)
role_permissions = sa.Table(
    "gov_role_permissions",
    metadata,
    *(sa.Column(c, sa.Text, primary_key=True) for c in ("org", "role", "permission")),
    sa.Column("included", sa.Boolean, nullable=False),  # false: may only be asked for, for a limited time
    sa.ForeignKeyConstraint(["org", "role"], ["gov_roles.org", "gov_roles.id"], name="fk_gov_role_permissions_role"),
    sa.ForeignKeyConstraint(
        ["org", "permission"], ["gov_permissions.org", "gov_permissions.id"], name="fk_gov_role_permissions_permission"
    ),
)
conflicts = sa.Table(
    "gov_conflicts",
    metadata,
    sa.Column("org", sa.Text, sa.ForeignKey("organisations.id", name="fk_gov_conflicts_org"), primary_key=True),
    sa.Column("id", sa.Text, primary_key=True),
    *_texts("name", "first", "second", "why"),
    sa.CheckConstraint("first <> second", name="two_duties"),
)
requests = sa.Table(
    "gov_requests",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    *_texts("org", "identity"),
    *_texts("role", "permission", empty=True),
    *_texts("basis"),
    sa.Column("until", sa.Date),
    *_texts("requested_by", "reason", "status"),
    sa.Column("made_on", sa.Date, nullable=False),
    _person("gov_requests", "identity"),
    _person("gov_requests", "requested_by"),
    *_what("gov_requests"),
    sa.CheckConstraint(_listed("status", REQUEST_STATES), name="status"),
    sa.UniqueConstraint("org", "id", "identity", "requested_by", name="uq_gov_requests_people"),
)
decisions = sa.Table(  # append-only
    "gov_decisions",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    *_texts("org"),
    sa.Column("request", sa.Integer, nullable=False),
    *_texts("identity", "requested_by", "step", "person"),
    sa.Column("approve", sa.Boolean, nullable=False),
    *_texts("reason"),
    sa.Column("day", sa.Date, nullable=False),
    # The names are repeated from the request, and this key keeps them equal. So the two checks below cannot be fooled
    sa.ForeignKeyConstraint(
        ["org", "request", "identity", "requested_by"],
        [f"gov_requests.{c}" for c in ("org", "id", "identity", "requested_by")],
        name="fk_gov_decisions_request",
    ),
    _person("gov_decisions", "person"),
    sa.CheckConstraint("person <> identity", name="own_access"),
    sa.CheckConstraint("person <> requested_by", name="own_request"),
    sa.CheckConstraint(_listed("step", STEPS), name="step"),
    sa.UniqueConstraint("org", "request", "person", name="uq_gov_decisions_person"),
    sa.UniqueConstraint("org", "request", "step", name="uq_gov_decisions_step"),
)
access = sa.Table(
    "gov_access",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    *_texts("org", "identity"),
    *_texts("role", "permission", empty=True),
    *_texts("basis"),
    sa.Column("since", sa.Date, nullable=False),
    sa.Column("until", sa.Date),
    *_texts("reason"),
    sa.Column("request", sa.Integer, sa.ForeignKey("gov_requests.id", name="fk_gov_access_request")),
    *_texts("approved_by", empty=True),
    sa.Column("last_used", sa.Date),
    _person("gov_access", "identity"),
    _person("gov_access", "approved_by"),
    *_what("gov_access"),
    sa.CheckConstraint("until IS NULL OR until >= since", name="period"),
    sa.CheckConstraint("approved_by IS NULL OR approved_by <> identity", name="self_approval"),
    sa.UniqueConstraint("org", "id", "identity", name="uq_gov_access_identity"),
)
passed = sa.Table(
    "gov_passed",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    *_texts("org", "giver", "receiver", "permission"),
    sa.Column("since", sa.Date, nullable=False),
    sa.Column("until", sa.Date),
    *_texts("reason"),
    _person("gov_passed", "giver"),
    _person("gov_passed", "receiver"),
    sa.ForeignKeyConstraint(
        ["org", "permission"], ["gov_permissions.org", "gov_permissions.id"], name="fk_gov_passed_permission"
    ),
    sa.CheckConstraint("giver <> receiver", name="itself"),
    sa.CheckConstraint("until IS NULL OR until >= since", name="period"),
)
reviews = sa.Table(
    "gov_reviews",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("org", sa.Text, sa.ForeignKey("organisations.id", name="fk_gov_reviews_org"), nullable=False),
    *_texts("name", "scope"),
    *(sa.Column(c, sa.Date, nullable=c == "closed_on") for c in ("due", "opened_on", "closed_on")),
    sa.CheckConstraint(_listed("scope", ("privileged", "all")), name="scope"),
    sa.UniqueConstraint("org", "id", name="uq_gov_reviews_org"),
)
review_items = sa.Table(
    "gov_review_items",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    *_texts("org"),
    sa.Column("review", sa.Integer, nullable=False),
    sa.Column("access", sa.Integer, nullable=False),
    *_texts("identity"),
    *_texts("person", empty=True),
    sa.Column("keep", sa.Boolean),
    *_texts("reason", empty=True),
    sa.Column("day", sa.Date),
    sa.ForeignKeyConstraint(["org", "review"], ["gov_reviews.org", "gov_reviews.id"], name="fk_gov_review_items_review"),
    sa.ForeignKeyConstraint(
        ["org", "access", "identity"],
        ["gov_access.org", "gov_access.id", "gov_access.identity"],
        name="fk_gov_review_items_access",
    ),
    _person("gov_review_items", "person"),
    sa.CheckConstraint("person IS NULL OR person <> identity", name="own_access"),
    sa.CheckConstraint(
        "(person IS NULL AND keep IS NULL AND reason IS NULL AND day IS NULL) OR "
        "(person IS NOT NULL AND keep IS NOT NULL AND reason IS NOT NULL AND day IS NOT NULL)",
        name="complete",
    ),
    sa.UniqueConstraint("review", "access", name="uq_gov_review_items_access"),
)
# Which logins belong to which organisation, and as whom they act there
members = sa.Table(
    "gov_members",
    metadata,
    sa.Column("org", sa.Text, sa.ForeignKey("organisations.id", name="fk_gov_members_org"), primary_key=True),
    sa.Column("username", sa.Text, sa.ForeignKey("users.username", name="fk_gov_members_username"), primary_key=True),
    *_texts("person", empty=True),
    _person("gov_members", "person"),
    sa.UniqueConstraint("org", "person", name="uq_gov_members_person"),  # one person, one login
)
TABLES = [permissions, roles, role_permissions, conflicts, requests, decisions, access, passed, reviews, review_items, members]
