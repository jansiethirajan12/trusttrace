"""Tables of application governance. The database itself refuses that somebody confirms their own assessment, agrees to their
own request, or agrees twice."""

from __future__ import annotations

import sqlalchemy as sa

from ...db.tables import metadata
from ..risk.tables import _decision, _texts, _to
from .model import KINDS_OF_REQUEST

OPEN = sa.text("status = 'open'")
UNDECIDED = sa.text("decided_by IS NULL")

assessments = sa.Table(
    "gov_app_assessments",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    *_texts("org", "app"),
    sa.Column("answers", sa.JSON, nullable=False),
    sa.Column("facts", sa.JSON, nullable=False),
    *_texts("person"),
    sa.Column("day", sa.Date, nullable=False),
    *_decision("gov_app_assessments", "confirmed", "person"),
    _to("gov_app_assessments", "app", "gov_application"),
    _to("gov_app_assessments", "person", "gov_identity"),
)
sa.Index(
    "one_waiting_app_assessment", assessments.c.org, assessments.c.app, unique=True,
    sqlite_where=UNDECIDED, postgresql_where=UNDECIDED,
)  # fmt: skip
requests = sa.Table(
    "gov_proposals",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    *_texts("org", "record", "kind", "topic"),
    *_texts("value", "before", empty=True),
    *_texts("person"),
    sa.Column("day", sa.Date, nullable=False),
    *_texts("reason", "status"),
    sa.Column("closed_on", sa.Date),
    sa.Column("affected", sa.JSON, nullable=False),
    sa.Column("rated_then", sa.Integer),
    sa.Column("tested_then", sa.Integer),
    _to("gov_proposals", "record", "gov_records"),
    _to("gov_proposals", "person", "gov_identity"),
    sa.CheckConstraint(f"kind IN ({', '.join(repr(k) for k in KINDS_OF_REQUEST)})", name="kind"),
    sa.CheckConstraint("status IN ('open', 'done', 'refused', 'withdrawn')", name="status"),
    sa.CheckConstraint("(status = 'open') = (closed_on IS NULL)", name="closed"),
    sa.UniqueConstraint("org", "id", "person", name="uq_gov_proposals_person"),  # lets an agreement name who asked
)
sa.Index(
    "one_open_request", requests.c.org, requests.c.record, requests.c.kind, requests.c.topic, unique=True,
    sqlite_where=OPEN, postgresql_where=OPEN,
)  # fmt: skip
agreements = sa.Table(
    "gov_agreements",
    metadata,
    sa.Column("org", sa.Text, primary_key=True),
    sa.Column("request", sa.Integer, primary_key=True, autoincrement=False),
    sa.Column("person", sa.Text, primary_key=True),
    *_texts("asked_by"),
    sa.Column("agree", sa.Boolean, nullable=False),
    *_texts("reason"),
    sa.Column("day", sa.Date, nullable=False),
    sa.ForeignKeyConstraint(
        ["org", "request", "asked_by"],
        [f"gov_proposals.{c}" for c in ("org", "id", "person")],
        name="fk_gov_agreements_request",
    ),
    _to("gov_agreements", "person", "gov_identity"),
    sa.CheckConstraint("person <> asked_by", name="own_request"),
)
TABLES = [assessments, requests, agreements]
