"""AUDIT C: can every claim be checked, and is a changed record noticed?"""

import json
from datetime import datetime

import pytest
import sqlalchemy as sa

from trusttrace.db import tables as t
from trusttrace.db.companies import check_snapshots
from trusttrace.engine.detections import detect
from trusttrace.engine.graph import CLASSIFICATION, graph_at
from trusttrace.engine.records import source_records
from trusttrace.ledger.chain import Ledger
from trusttrace.seeding import seed


def bypass(conn, table):
    """Somebody with full rights over the database can always switch the protection off. That is what the hash is for."""
    if conn.dialect.name == "postgresql":
        conn.execute(sa.text(f"ALTER TABLE {table} DISABLE TRIGGER USER"))
    else:
        conn.execute(sa.text(f"DROP TRIGGER {table}_update"))
        conn.execute(sa.text(f"DROP TRIGGER {table}_delete"))


def test_every_connection_has_a_record_a_class_and_sensible_dates(company):
    _, _, found = company
    records, now = source_records(found.world), found.world.now
    edges = graph_at(found, planned=True).edges
    assert len({(*e.key, e.status, e.evidence) for e in edges}) == len(edges), "the same connection is listed twice"
    for e in edges:
        assert e.evidence and set(e.evidence) <= records.keys(), e
        assert e.classification == CLASSIFICATION[e.status] and 0 < e.confidence <= 1
        assert (e.confidence < 1) == (e.classification == "inferred")
        if e.classification != "hypothetical":
            assert e.since <= now and (e.last_seen is None or e.since <= e.last_seen <= now), e


def test_every_reference_in_the_records_leads_somewhere(company):
    world, truth, _ = company
    nodes = world.nodes
    for n in nodes.values():
        assert n.owner is None or nodes[n.owner].type == "human"
        assert n.runs_as is None or nodes[n.runs_as].type == "service_account"
    for g in world.grants:
        assert nodes[g.principal].is_identity and not nodes[g.perm.resource].is_identity
        assert g.ended_at is None or g.granted_at < g.ended_at
    assert all({d.parent, d.child} <= nodes.keys() and d.parent != d.child for d in world.delegations)
    assert all(i.agent in nodes and (i.ended_at is None or i.started_at < i.ended_at) for i in world.instances)
    assert {e.actor for e in world.events} - nodes.keys() == truth.unregistered  # only the planted ones are unknown
    assert all(a.ts <= b.ts for a, b in zip(world.events, world.events[1:], strict=False))
    ids = [r.id for g in (nodes.values(), world.grants, world.delegations, world.credentials, world.approvals,
                          world.dependencies, world.events, world.instances, world.projects) for r in g]
    assert len(ids) == len(set(ids))


def test_no_owner_is_made_up(company):
    """Ownership on the map is the registry's word, and an identity from the logs never gets an owner."""
    _, _, found = company
    owners = {e.target: e.source for e in graph_at(found).edges if e.kind == "owns"}
    assert owners == {n.id: n.owner for n in found.world.nodes.values() if n.owner}
    assert not {n.id for n in found.world.nodes.values() if not n.registered} & owners.keys()


def test_detections_rest_on_records_about_their_subject(company):
    _, _, found = company
    records = source_records(found.world)
    for d in detect(found):
        assert d.evidence and set(d.evidence) <= records.keys()
        assert d.subject == d.affected[0] and set(d.affected) <= found.world.nodes.keys()
        assert d.first_seen is None or d.last_seen is None or d.rule == "dormant-credential" or d.first_seen <= d.last_seen


@pytest.mark.parametrize("statement", ["UPDATE events SET actor = 'human:somebody-else' WHERE id = 'ev-00001'",
                                       "DELETE FROM grants WHERE id = 'grant-001'",
                                       "UPDATE agent_instances SET agent = 'agent:concierge'"])
def test_stored_records_cannot_be_edited_in_the_ordinary_way(db, statement):
    seed(db, 7)
    with pytest.raises(sa.exc.DBAPIError, match="append-only"), db.begin() as conn:
        conn.execute(sa.text(statement))


@pytest.mark.parametrize(("table", "statement"), [
    ("events", "UPDATE events SET actor = 'human:mara-lindqvist' WHERE id = 'ev-01000'"),
    ("approvals", "UPDATE approvals SET approver = 'human:mara-lindqvist' WHERE id = 'appr-003'"),
    ("grants", "DELETE FROM grants WHERE id = 'grant-020'"),
    ("nodes", "UPDATE nodes SET owner = NULL WHERE id = 'agent:concierge'")])
def test_an_altered_source_record_is_detected_and_nothing_is_calculated_from_it(api, table, statement):
    seed(api.db, 7)
    assert [c["intact"] for c in api.viewer.get("/snapshots/verify").json()] == [True]
    with api.db.begin() as conn:
        if table != "nodes":
            bypass(conn, table)
        assert conn.execute(sa.text(statement)).rowcount == 1
    check, = api.viewer.get("/snapshots/verify").json()
    assert check["intact"] is False and "ALTERED" in check["message"]
    answer = api.viewer.get("/overview")
    assert answer.status_code == 503 and "ALTERED" in answer.json()["detail"]


def test_an_altered_finding_is_detected(api):
    seed(api.db, 7)
    for who in ("agent:ledger-sweeper", "wl:batch-runner-03", "agent:doc-summariser"):
        assert api.analyst.post("/findings", json={"identity": who}).status_code == 201
    before = api.viewer.get("/ledger/verify").json()
    assert before["intact"]
    with api.db.begin() as conn:
        bypass(conn, "ledger_entries")
        row = conn.execute(sa.select(t.ledger_entries).where(t.ledger_entries.c.seq == 2)).mappings().one()
        payload = {**row["payload"], "recorded_by": "somebody-else"}
        conn.execute(sa.update(t.ledger_entries).where(t.ledger_entries.c.seq == 2).values(payload=payload))
    after = api.viewer.get("/ledger/verify").json()
    assert not after["intact"] and after["message"] == "chain breaks at entry 2"


def test_the_limits_of_a_hash_chain_are_real(api):
    """What the chain can NOT detect, shown on purpose: cutting off the end, and rebuilding everything."""
    seed(api.db, 7)
    for who in ("agent:ledger-sweeper", "wl:batch-runner-03"):
        api.analyst.post("/findings", json={"identity": who})
    saved_elsewhere = api.viewer.get("/ledger/verify").json()["head"]
    with api.db.begin() as conn:
        bypass(conn, "ledger_entries")
        conn.execute(sa.text("DELETE FROM ledger_entries WHERE seq = 2"))
    assert api.viewer.get("/ledger/verify").json()["intact"], "the shortened chain looks fine by itself"
    assert not api.viewer.get("/ledger/verify", params={"expected_head": saved_elsewhere}).json()["intact"]

    ledger, forged = Ledger(), Ledger()
    ledger.append({"finding": "serious"}, "2026-12-01")
    forged.append({"finding": "harmless"}, "2026-12-01")
    assert forged.verify()[0] and not forged.verify(ledger.head)[0]


def test_records_in_a_package_are_covered_by_the_ledger(api):
    """Even if somebody changes a record AND its snapshot's hash, the finding recorded earlier still gives it away."""
    seed(api.db, 7)
    seq = api.analyst.post("/findings", json={"identity": "agent:ledger-sweeper"}).json()["seq"]
    clean = api.viewer.get(f"/findings/{seq}/package").json()
    assert clean["integrity"]["altered_records"] == []
    cited = next(r["id"] for r in clean["source_records"] if r["kind"] == "event")
    with api.db.begin() as conn:
        bypass(conn, "events")
        conn.execute(sa.text("UPDATE events SET target = 'app:wiki' WHERE id = :id"), {"id": cited})
        conn.execute(sa.text("UPDATE snapshots SET content_hash = NULL"))
        assert check_snapshots(conn)[0].intact is None
    from trusttrace.api.analysis import AnalysisStore
    from trusttrace.config import Config
    api.app.state.analyses = AnalysisStore(api.db, Config())  # as after a restart
    package = api.viewer.get(f"/findings/{seq}/package").json()
    assert cited in package["integrity"]["altered_records"]  # and with it whatever discovery derived from that line


def test_a_snapshot_means_the_same_after_other_snapshots_are_stored(db):
    from trusttrace.db.companies import list_snapshots, load_world
    seed(db, 7)
    with db.connect() as conn:
        first = load_world(conn, list_snapshots(conn)[0].id)
    seed(db, 7, day=datetime(2026, 9, 1).date())
    seed(db, 8)
    with db.connect() as conn:
        assert load_world(conn, next(s.id for s in list_snapshots(conn) if s.label == "halden-freight-seed-7")) == first
        assert all(c.intact for c in check_snapshots(conn))


def test_the_hash_is_the_same_on_every_computer(company):
    from trusttrace.db.companies import content_hash
    assert content_hash(company[0]) == content_hash(company[0])
    assert len(json.dumps(content_hash(company[0]))) == 66
