"""Simulations and recorded findings. Nothing here can change a real system, or even the stored company."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import Field

from ..db.companies import NoSnapshot
from ..db.records import append_to_ledger, audit, read_ledger
from ..domain import Perm
from ..engine.attack import RULES, attack_graph, compete, containment_points
from ..engine.findings import ASSUMPTIONS, investigate, outcome_summary
from ..engine.remediation import ContainmentLab, Fix, Outcome, credentials_of
from ..ledger.package import build_package, to_json
from ..ledger.pdf import to_pdf
from .analysis import Analysis, current
from .guard import Recorder, Simulator, Viewer
from .people import Body

router = APIRouter()
Now = Annotated[Analysis, Depends(current)]
WARNING = "Simulation. A path means the permissions allow it, not that a vulnerability was confirmed."


class Target(Body):
    identity: str


AttackRule = Literal["implied-access", "runtime-takeover", "stored-secrets", "instruct-agent", "service-disruption"]


class Breach(Target):
    credential: str = Field("", description="assume that only this credential was stolen, not the whole identity taken over")
    without_rules: list[AttackRule] = Field([], max_length=5, description="attack rules to leave out, to see what they add")

    def lab(self, a: Analysis) -> ContainmentLab:
        who = a.identity(self.identity)
        if self.credential and self.credential not in credentials_of(a.world, who):
            raise HTTPException(422, f"{self.credential} is not a credential of {who}")
        cfg = replace(a.cfg, attack_rules_off=tuple(sorted({*a.cfg.attack_rules_off, *self.without_rules})))
        return ContainmentLab(a.world, who, cfg, self.credential or None)

    def note(self) -> dict:
        """For the audit log: what was assumed."""
        return {k: v for k, v in (("credential", self.credential), ("without_rules", sorted(set(self.without_rules)))) if v}


class FixRequest(Body):
    kind: Literal["revoke-permission", "require-approval", "time-limit", "restrict-tool", "disable-identity",
                  "remove-delegation", "rotate-credential"]
    identity: str = ""
    resource: str = ""
    action: Literal["read", "write", "deploy", "admin"] | None = None
    ref: str = Field("", description="the delegation, application or credential id")


class Trial(Breach):
    fixes: list[FixRequest] = Field(min_length=1, max_length=5)


def _to_fix(sent: FixRequest, a: Analysis) -> Fix:
    """A fix that matches nothing would look harmless ("breaks nothing"), so a wrong name must be an error."""
    w = a.world

    def expect(ok: object, problem: str) -> None:
        if not ok:
            raise HTTPException(422, f"{sent.kind}: {problem}")

    if sent.kind == "remove-delegation":
        expect(any(d.id == sent.ref for d in w.delegations), "ref must be an existing delegation")
        return Fix(sent.kind, ref=sent.ref)
    expect(sent.identity in w.nodes and w.nodes[sent.identity].is_identity, "identity is unknown")
    if sent.kind == "disable-identity":
        return Fix(sent.kind, sent.identity)
    if sent.kind == "restrict-tool":
        expect(sent.ref in w.nodes, "ref must be an existing application or data asset")
        return Fix(sent.kind, sent.identity, ref=sent.ref)
    if sent.kind == "rotate-credential":
        used = credentials_of(w, sent.identity) | {e.credential for e in w.events if e.actor == sent.identity}
        expect(sent.ref and sent.ref in used, "ref must be a credential of this identity")
        return Fix(sent.kind, sent.identity, ref=sent.ref)
    expect(sent.action, "action is needed")
    perm = Perm(sent.resource, sent.action)
    expect(perm in a.authority.get(sent.identity, {}), f"{sent.identity} does not hold {perm}")
    return Fix(sent.kind, sent.identity, perm)


def _from_fix(fix: Fix) -> dict:
    """The same shape that /simulations/fixes accepts, so a suggestion can be sent straight back in."""
    sent = {"kind": fix.kind, "identity": fix.identity, "ref": fix.ref}
    return {**sent, "resource": fix.perm.resource, "action": fix.perm.action} if fix.perm else sent


def _outcome(o: Outcome) -> dict:
    return {**outcome_summary(o), "fixes": [_from_fix(f) for f in o.fixes]}


def _log(request: Request, who: str, action: str, target: str, **detail) -> None:
    with request.app.state.db.begin() as conn:
        audit(conn, who, action, target, **detail)


@router.post("/simulations/rehearse", tags=["simulation"])
def rehearse_breach(body: Breach, request: Request, account: Simulator, a: Now) -> dict:
    """If this identity were compromised, or one of its credentials stolen, what could be reached?"""
    lab = body.lab(a)
    r, cfg = lab.before, lab.cfg
    _log(request, account.username, "simulation.rehearse", body.identity, **body.note())
    points = containment_points(a.world, body.identity, cfg, attack_graph(a.world, a.authority, cfg)) if r.targets else []

    def path(p) -> dict:
        return {"nodes": p.nodes, "states": p.states, "rules": p.rules, "target": p.target, "needs_approval": p.gated}

    return {"warning": WARNING, "assumptions": ASSUMPTIONS, "identity": body.identity, "credential": body.credential,
            "without_rules": sorted(cfg.attack_rules_off), "exposure": r.exposure,
            "targets": r.targets, "direct": r.direct, "indirect": r.indirect, "identities": r.identities,
            "downstream": [{"id": id, "steps": steps} for id, steps in r.downstream],
            "containment_points": [{"state": p.state, "protects": p.protects, "removes": p.removes,
                                    "share": round(p.removes / r.exposure, 3)} for p in points[:10]],
            "path_count": len(r.paths), "path_count_is_minimum": r.truncated, "path_step_limit": cfg.max_path_steps,
            "paths": [path(p) for p in r.paths[:50]],
            "notable_paths": {name: path(p) if p else None for name, p in compete(a.world, r, cfg).items()},
            "rules": {rule: RULES[rule] for rule in sorted({x for p in r.paths for x in p.rules})}}


@router.post("/simulations/containment", tags=["simulation"])
def containment(body: Breach, request: Request, account: Simulator, a: Now) -> dict:
    """Try every sensible fix on a copy and recommend the smallest effective one."""
    lab = body.lab(a)
    best = lab.recommend()
    _log(request, account.username, "simulation.containment", body.identity, **body.note())
    return {"warning": WARNING, "assumptions": ASSUMPTIONS, "identity": body.identity,
            "recommendation": _outcome(best) if best else None,
            "options": [_outcome(o) for o in lab.rank()]}


@router.post("/simulations/fixes", tags=["simulation"])
def try_fixes(body: Trial, request: Request, account: Simulator, a: Now) -> dict:
    """Try your own combination of fixes on a copy."""
    lab = body.lab(a)
    outcome = lab.test(*(_to_fix(f, a) for f in body.fixes))
    _log(request, account.username, "simulation.fixes", body.identity, fixes=outcome.label, **body.note())
    return {"warning": WARNING, "assumptions": ASSUMPTIONS, "identity": body.identity, **_outcome(outcome)}


@router.post("/findings", status_code=201, tags=["evidence"])
def record_finding(body: Target, request: Request, account: Recorder, a: Now) -> dict:
    """The server investigates and records its own result. A caller cannot submit a finding of their own making."""
    finding = investigate(a.found, a.identity(body.identity), a.cfg)
    with request.app.state.db.begin() as conn:  # both are stored, or neither is
        entry = append_to_ledger(conn, a.seal(finding, account.username))
        audit(conn, account.username, "finding.recorded", body.identity, seq=entry.seq, finding=finding["id"])
    return {"seq": entry.seq, "hash": entry.hash, "finding": finding}


@router.get("/findings", tags=["evidence"])
def findings(request: Request, _: Viewer) -> list[dict]:
    """The recorded findings, newest first."""
    with request.app.state.db.connect() as conn:
        entries = read_ledger(conn).entries
    return [{"seq": e.seq, "recorded_at": e.recorded_at, "recorded_by": e.payload["recorded_by"], "hash": e.hash,
             "id": e.payload["finding"]["id"],
             "subject": e.payload["finding"].get("identity") or e.payload["finding"]["project"],
             "rules": e.payload["finding"]["rules"]} for e in reversed(entries)]


@router.get("/findings/{seq}", tags=["evidence"])
def finding(seq: int, request: Request, _: Viewer) -> dict:
    """One ledger entry, exactly as recorded."""
    with request.app.state.db.connect() as conn:
        entry = next((e for e in read_ledger(conn).entries if e.seq == seq), None)
    if entry is None:
        raise HTTPException(404, f"no ledger entry {seq}")
    return vars(entry)


@router.get("/findings/{seq}/package", tags=["evidence"], response_class=Response,
            responses={200: {"content": {"application/json": {}, "application/pdf": {}}}})
def package(seq: int, request: Request, account: Viewer, format: Literal["json", "pdf"] = "json") -> Response:
    """The investigation package: the ledger entry, every record it cites, and whether the ledger is intact."""
    state = request.app.state
    with state.db.connect() as conn:
        ledger = read_ledger(conn)
    entry = next((e for e in ledger.entries if e.seq == seq), None)
    if entry is None:
        raise HTTPException(404, f"no ledger entry {seq}")
    try:
        find = state.analyses.named(entry.payload["snapshot"]).source_record
    except NoSnapshot:
        find = {}.get  # the package then lists every cited record as missing
    made = build_package(entry, ledger, find, account.username, datetime.now(UTC))
    _log(request, account.username, "package.exported", str(made["entry"]["payload"]["finding"]["id"]), seq=seq, format=format)
    content = to_pdf(made) if format == "pdf" else to_json(made).encode()
    return Response(content, media_type=f"application/{format}", headers={
        "Content-Disposition": f'attachment; filename="trusttrace-package-{seq}.{format}"'})


@router.get("/ledger/verify", tags=["evidence"])
def verify(request: Request, _: Viewer, expected_head: str | None = None) -> dict:
    """Recalculates every hash. Pass a head hash you saved elsewhere to also detect a completely rebuilt ledger."""
    with request.app.state.db.connect() as conn:
        ledger = read_ledger(conn)
    intact, message = ledger.verify(expected_head)
    return {"intact": intact, "message": message, "head": ledger.head,
            "note": "Tamper-evident, not tamper-proof: keep a copy of the head hash somewhere else."}
