"""The governance tables, made from the description in model.py.

Every key starts with the organisation, and every connection carries it. So no record can refer to another organisation's.
What may be connected to what is a foreign key as well: a wrong connection is refused by the database, not only by Python.
"""

from __future__ import annotations

import sqlalchemy as sa

from ..db.tables import UtcTime, metadata
from .model import BASES, KINDS, Field


def _listed(column: str, options) -> str:
    return f"{column} IN ({', '.join(repr(o) for o in options)})"


organisations = sa.Table(
    "organisations",
    metadata,
    sa.Column("id", sa.Text, primary_key=True),
    sa.Column("name", sa.Text, nullable=False),
    sa.Column("about", sa.Text, nullable=False),
    sa.Column("frozen_on", sa.Date),
)

# One row per record of any kind. The details of each kind are in a table of its own
records = sa.Table(
    "gov_records",
    metadata,
    sa.Column("org", sa.Text, sa.ForeignKey("organisations.id", name="fk_gov_records_org"), primary_key=True),
    sa.Column("id", sa.Text, primary_key=True),
    sa.Column("kind", sa.Text, nullable=False),
    sa.Column("name", sa.Text, nullable=False),
    sa.Column("status", sa.Text, nullable=False),
    sa.Column(
        "version", sa.Integer, nullable=False
    ),  # goes up with every change, so nobody overwrites a change they have not seen
    sa.UniqueConstraint("org", "id", "kind", name="uq_gov_records_kind"),  # lets a foreign key demand a certain kind
    sa.CheckConstraint(
        " OR ".join(f"(kind = '{k.name}' AND {_listed('status', k.statuses)})" for k in KINDS.values()), name="status"
    ),
)


def _column(f: Field) -> sa.Column:
    kind = {"date": sa.Date, "flag": sa.Boolean}.get(f.type, sa.Text)
    return sa.Column(f.name, kind, nullable=not f.required)


def _detail_table(name: str) -> sa.Table:
    spec, table = KINDS[name], "gov_" + name.replace("-", "_")
    rules = [sa.CheckConstraint(_listed(f.name, f.options), name=f.name) for f in spec.fields if f.type == "choice"]
    people = [
        sa.ForeignKeyConstraint(["org", f.name], ["gov_identity.org", "gov_identity.id"], name=f"fk_{table}_{f.name}")
        for f in spec.fields
        if f.type == "person"
    ]
    return sa.Table(
        table,
        metadata,
        sa.Column("org", sa.Text, primary_key=True),
        sa.Column("id", sa.Text, primary_key=True),
        sa.Column("kind", sa.Text, nullable=False),
        *(_column(f) for f in spec.fields),
        sa.ForeignKeyConstraint(
            ["org", "id", "kind"], ["gov_records.org", "gov_records.id", "gov_records.kind"], name=f"fk_{table}_record"
        ),
        sa.CheckConstraint(f"kind = '{name}'", name="kind"),
        *rules,
        *people,
    )


details = {name: _detail_table(name) for name in KINDS}

# Which connections make sense, as rows. Later phases add rows instead of rebuilding a table
relation_types = sa.Table(
    "gov_relation_types",
    metadata,
    *(sa.Column(c, sa.Text, primary_key=True) for c in ("relation", "source_kind", "target_kind")),
)

links = sa.Table(
    "gov_links",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("org", sa.Text, nullable=False),
    *(sa.Column(c, sa.Text, nullable=False) for c in ("relation", "source", "source_kind", "target", "target_kind", "basis")),
    sa.Column("since", sa.Date, nullable=False),
    sa.Column("until", sa.Date),
    sa.Column("note", sa.Text, nullable=False),
    *(
        sa.ForeignKeyConstraint(
            ["org", end, f"{end}_kind"], ["gov_records.org", "gov_records.id", "gov_records.kind"], name=f"fk_gov_links_{end}"
        )
        for end in ("source", "target")
    ),
    sa.ForeignKeyConstraint(
        ["relation", "source_kind", "target_kind"],
        ["gov_relation_types.relation", "gov_relation_types.source_kind", "gov_relation_types.target_kind"],
        name="fk_gov_links_relation",
    ),
    sa.CheckConstraint(_listed("basis", BASES), name="basis"),
    sa.CheckConstraint("source <> target", name="itself"),
    sa.CheckConstraint("until IS NULL OR until >= since", name="period"),
)
sa.Index(
    "uq_gov_links_current",
    links.c.org,
    links.c.relation,
    links.c.source,
    links.c.target,
    unique=True,
    postgresql_where=links.c.until.is_(None),
    sqlite_where=links.c.until.is_(None),
)

ownerships = sa.Table(
    "gov_ownerships",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    *(sa.Column(c, sa.Text, nullable=False) for c in ("org", "record", "role", "owner")),
    sa.Column("since", sa.Date, nullable=False),
    sa.Column("until", sa.Date),
    sa.Column("reason", sa.Text, nullable=False),
    sa.Column("approved_by", sa.Text),
    sa.ForeignKeyConstraint(["org", "record"], ["gov_records.org", "gov_records.id"], name="fk_gov_ownerships_record"),
    *(
        sa.ForeignKeyConstraint(["org", c], ["gov_identity.org", "gov_identity.id"], name=f"fk_gov_ownerships_{c}")
        for c in ("owner", "approved_by")
    ),
    sa.CheckConstraint("until IS NULL OR until > since", name="period"),
    sa.CheckConstraint("approved_by IS NULL OR approved_by <> owner", name="self_approval"),
    sa.UniqueConstraint("org", "record", "role", "since", name="uq_gov_ownerships_start"),
)
sa.Index(
    "uq_gov_ownerships_current",
    ownerships.c.org,
    ownerships.c.record,
    ownerships.c.role,
    unique=True,
    postgresql_where=ownerships.c.until.is_(None),
    sqlite_where=ownerships.c.until.is_(None),
)

# Append-only, like the audit log: what was changed, by whom, why, and how it looked before
history = sa.Table(
    "gov_history",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("org", sa.Text, nullable=False),
    sa.Column("record", sa.Text, nullable=False),
    sa.Column("other", sa.Text),  # the second record, if two were connected
    sa.Column("at", UtcTime, nullable=False),
    *(sa.Column(c, sa.Text, nullable=False) for c in ("by", "action", "reason")),
    sa.Column("before", sa.JSON, nullable=False),
    sa.Column("after", sa.JSON, nullable=False),
    sa.ForeignKeyConstraint(["org", "record"], ["gov_records.org", "gov_records.id"], name="fk_gov_history_record"),
    sa.Index("ix_gov_history_record", "org", "record"),
)

# An approval needs somebody who approved it, and that cannot be the person who asked
details["exception"].append_constraint(
    sa.CheckConstraint("approved_by IS NULL OR approved_by <> requested_by", name="self_approval")
)
