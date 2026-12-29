"""The database tables, described once.

Every company table is keyed by (snapshot_id, id). A snapshot is the whole company at one moment, and is never
edited, so two snapshots can be compared later. `position` keeps the original order: the engines must see
exactly the same input after a round trip through the database.
"""

from __future__ import annotations

from datetime import UTC, datetime

import sqlalchemy as sa

metadata = sa.MetaData(naming_convention={
    "ix": "ix_%(table_name)s_%(column_0_name)s", "uq": "uq_%(table_name)s_%(column_0_name)s",
    "fk": "fk_%(table_name)s_%(column_1_name)s", "pk": "pk_%(table_name)s", "ck": "ck_%(table_name)s_%(constraint_name)s",
})


class UtcTime(sa.TypeDecorator):
    """Always hands back times marked as UTC. A time without a zone is a bug, so it is refused."""

    impl = sa.DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("a time without a time zone cannot be stored")
        return value.astimezone(UTC)

    def process_result_value(self, value: datetime | None, dialect) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _col(name: str, kind=sa.Text, optional: bool = False) -> sa.Column:
    return sa.Column(name, kind, nullable=optional)


def _company_table(name: str, *columns: sa.Column, nodes: tuple[str, ...] = ()) -> sa.Table:
    """`nodes` lists the columns that must point at a registered node in the same snapshot."""
    return sa.Table(
        name, metadata,
        sa.Column("snapshot_id", sa.Integer, sa.ForeignKey("snapshots.id"), primary_key=True),
        sa.Column("id", sa.Text, primary_key=True),
        _col("position", sa.Integer), *columns,
        *(sa.ForeignKeyConstraint(["snapshot_id", c], ["nodes.snapshot_id", "nodes.id"], name=f"fk_{name}_{c}")
          for c in nodes))


snapshots = sa.Table(
    "snapshots", metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("label", sa.Text, nullable=False, unique=True),
    _col("as_of", UtcTime), _col("created_at", UtcTime),
    _col("content_hash", optional=True))  # empty for snapshots stored before this check existed

nodes = _company_table(
    "nodes", _col("type"), _col("name"), _col("created_at", UtcTime), _col("owner", optional=True), _col("purpose"),
    _col("status"), _col("registered", sa.Boolean), _col("criticality", sa.Integer), _col("data_class", optional=True),
    _col("monitored", sa.Float), _col("runs_as", optional=True), _col("vendor", optional=True),
    _col("retired_at", UtcTime, optional=True), nodes=("owner", "runs_as", "vendor"))

grants = _company_table(
    "grants", _col("principal"), _col("resource"), _col("action"), _col("granted_at", UtcTime),
    _col("ended_at", UtcTime, optional=True), _col("basis"), nodes=("principal", "resource"))

delegations = _company_table(
    "delegations", _col("parent"), _col("child"), _col("mode"), _col("created_at", UtcTime), _col("scope", sa.JSON),
    _col("ended_at", UtcTime, optional=True), _col("status"), _col("evidence", sa.JSON), _col("beyond_parent", sa.JSON),
    nodes=("parent", "child"))

credentials = _company_table(
    "credentials", _col("subject"), _col("created_at", UtcTime), _col("expires_at", UtcTime, optional=True),
    _col("stored_in", optional=True), nodes=("subject", "stored_in"))

# The approver has no foreign key: it may be a committee, which is not an account
approvals = _company_table(
    "approvals", _col("subject"), _col("approver"), _col("scope", sa.JSON), _col("granted_at", UtcTime),
    _col("expires_at", UtcTime, optional=True), nodes=("subject",))

dependencies = _company_table("dependencies", _col("source"), _col("target"), _col("since", UtcTime),
                              nodes=("source", "target"))

workflows = _company_table("workflows", _col("name"), _col("service"), _col("steps", sa.JSON),
                           _col("documented", sa.Boolean), nodes=("service",))

# No foreign keys on actor or target ON PURPOSE. Logs mention identities the registry has never heard of,
# and those are exactly what discovery looks for. A foreign key would reject the evidence.
events = _company_table(
    "events", _col("ts", UtcTime), _col("source"), _col("type"), _col("actor"), _col("target"), _col("action"),
    _col("credential", optional=True), _col("trace", optional=True), _col("success", sa.Boolean), _col("scope", sa.JSON),
    _col("instance", optional=True), _col("old_value", optional=True))
sa.Index("ix_events_actor", events.c.snapshot_id, events.c.actor)

# Only registered agents. A copy that is missing here but appears in an event is a finding, not an error
agent_instances = _company_table("agent_instances", _col("agent"), _col("started_at", UtcTime),
                                 _col("ended_at", UtcTime, optional=True), _col("host"), nodes=("agent",))

# A plan is one document: its parts do not exist in the company yet, so there is nothing to point foreign keys at
projects = _company_table(
    "projects", _col("name"), _col("kind"), _col("owner"), _col("summary"), _col("go_live", UtcTime),
    _col("change", sa.JSON), _col("evidence", sa.JSON), nodes=("owner",))

# --- Append-only tables: a database trigger rejects every change or deletion of a row ---

# The payload is JSON text, not JSONB: JSONB rewrites its content, and the hash must cover exactly what was stored
ledger_entries = sa.Table(
    "ledger_entries", metadata,
    sa.Column("seq", sa.Integer, primary_key=True, autoincrement=False),
    _col("recorded_at"), _col("payload", sa.JSON), _col("previous"), _col("hash"),
    sa.UniqueConstraint("previous"), sa.UniqueConstraint("hash"))

audit_log = sa.Table(
    "audit_log", metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    _col("at", UtcTime), _col("actor"), _col("action"), _col("target"), _col("outcome"), _col("detail", sa.JSON),
    sa.Index("ix_audit_log_actor", "actor", "action", "at"))

# Results of the Research Lab. All of them stay, so nobody can keep only the ones they like
experiments = sa.Table(
    "experiments", metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    _col("at", UtcTime), _col("by"), _col("settings", sa.JSON), _col("result", sa.JSON), _col("fingerprint"))

users = sa.Table(
    "users", metadata,
    sa.Column("username", sa.Text, primary_key=True),
    _col("password_hash"), _col("role"), _col("active", sa.Boolean),
    _col("token_version", sa.Integer),  # raising it makes every older token invalid
    _col("created_at", UtcTime),
    sa.CheckConstraint("role IN ('viewer', 'analyst', 'admin')", name="role"))
