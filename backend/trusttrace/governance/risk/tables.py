"""Tables of risk assessment. The database itself refuses that
somebody confirms their own rating or agrees to their own proposal."""

from __future__ import annotations

import sqlalchemy as sa

from ...db.tables import metadata
from .model import TREATMENTS


def _texts(*names: str, empty: bool = False) -> list[sa.Column]:
    return [sa.Column(n, sa.Text, nullable=empty) for n in names]


def _to(table: str, column: str, target: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(["org", column], [f"{target}.org", f"{target}.id"], name=f"fk_{table}_{column}")


def _decision(table: str, flag: str, other: str) -> list:
    """Either nobody has decided, or everything about the decision is there. And it was somebody else."""
    parts = ("decided_by", flag, "decision_reason", "decided_on")
    return [
        *_texts("decided_by", empty=True),
        sa.Column(flag, sa.Boolean),
        *_texts("decision_reason", empty=True),
        sa.Column("decided_on", sa.Date),
        _to(table, "decided_by", "gov_identity"),
        sa.CheckConstraint(
            f"({' AND '.join(f'{p} IS NULL' for p in parts)}) OR ({' AND '.join(f'{p} IS NOT NULL' for p in parts)})",
            name="complete",
        ),
        sa.CheckConstraint(f"decided_by IS NULL OR decided_by <> {other}", name="own_work"),
    ]


methods = sa.Table(  # append-only: an old rating must be able to show the method it used
    "gov_risk_methods",
    metadata,
    sa.Column("org", sa.Text, sa.ForeignKey("organisations.id", name="fk_gov_risk_methods_org"), primary_key=True),
    sa.Column("version", sa.Integer, primary_key=True, autoincrement=False),
    sa.Column("body", sa.JSON, nullable=False),
    *_texts("made_by", "reason"),
    sa.Column("made_on", sa.Date, nullable=False),
)
assessments = sa.Table(
    "gov_assessments",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    *_texts("org", "risk"),
    sa.Column("method", sa.Integer, nullable=False),
    *_texts("category", "scenario"),
    sa.Column("likelihood", sa.Integer, nullable=False),
    *_texts("likelihood_reason"),
    sa.Column("impacts", sa.JSON, nullable=False),
    *_texts("impact_reason"),
    sa.Column("controls", sa.JSON, nullable=False),
    *_texts("inherent", "residual"),
    *(sa.Column(c, sa.Integer, nullable=False) for c in ("likelihood_after", "impact_after")),
    sa.Column("why", sa.JSON, nullable=False),
    *_texts("person"),
    sa.Column("day", sa.Date, nullable=False),
    *_decision("gov_assessments", "confirmed", "person"),
    _to("gov_assessments", "risk", "gov_risk"),
    _to("gov_assessments", "person", "gov_identity"),
    sa.ForeignKeyConstraint(
        ["org", "method"], ["gov_risk_methods.org", "gov_risk_methods.version"], name="fk_gov_assessments_method"
    ),
    sa.UniqueConstraint("org", "id", "risk", name="uq_gov_assessments_risk"),
)
treatments = sa.Table(
    "gov_treatments",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    *_texts("org", "risk"),
    sa.Column("assessment", sa.Integer, nullable=False),
    *_texts("rating", "kind", "plan"),
    sa.Column("until", sa.Date),
    *_texts("proposed_by"),
    sa.Column("proposed_on", sa.Date, nullable=False),
    *_decision("gov_treatments", "agreed", "proposed_by"),
    sa.Column("ended_on", sa.Date),
    *_texts("ended_because", empty=True),
    sa.ForeignKeyConstraint(
        ["org", "assessment", "risk"],
        [f"gov_assessments.{c}" for c in ("org", "id", "risk")],
        name="fk_gov_treatments_assessment",
    ),
    _to("gov_treatments", "proposed_by", "gov_identity"),
    sa.CheckConstraint(f"kind IN ({', '.join(repr(k) for k in TREATMENTS)})", name="kind"),
    sa.CheckConstraint("(kind = 'accept') = (until IS NOT NULL)", name="limited"),  # nothing is accepted for ever
    sa.UniqueConstraint("org", "id", name="uq_gov_treatments_org"),
)
for name, state in (("one_agreed_treatment", "agreed"), ("one_proposed_treatment", "agreed IS NULL")):
    where = sa.text(f"ended_on IS NULL AND {state}")
    sa.Index(name, treatments.c.org, treatments.c.risk, unique=True, sqlite_where=where, postgresql_where=where)
sa.Index(
    "one_waiting_assessment",
    assessments.c.org,
    assessments.c.risk,
    unique=True,
    sqlite_where=sa.text("decided_by IS NULL"),
    postgresql_where=sa.text("decided_by IS NULL"),
)
actions = sa.Table(
    "gov_actions",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    *_texts("org"),
    sa.Column("treatment", sa.Integer, nullable=False),
    *_texts("what", "owner"),
    sa.Column("due", sa.Date, nullable=False),
    sa.Column("done_on", sa.Date),
    *_texts("done_by", "note", "evidence", empty=True),
    sa.Column("rated_then", sa.Integer),
    _to("gov_actions", "treatment", "gov_treatments"),
    _to("gov_actions", "owner", "gov_identity"),
    _to("gov_actions", "done_by", "gov_identity"),
    _to("gov_actions", "evidence", "gov_evidence"),
    sa.CheckConstraint("(done_on IS NULL) = (done_by IS NULL) AND (done_on IS NULL) = (note IS NULL)", name="complete"),
)
TABLES = [methods, assessments, treatments, actions]
