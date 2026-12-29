"""Writes answers without any AI model, from the facts and a table of fixed sentences. Free, private and always available."""

from __future__ import annotations

from .check import Statement
from .facts import Dossier, Fact

# kind of problem: (a possible explanation, what to look at next). {who} is filled in with the subject
IDEAS: dict[str, tuple[str, str]] = {
    "unregistered-identity": (
        "{who} may have been set up for a test or a migration and then forgotten.",
        "Ask the team behind whatever hands authority to {who} who set it up, and look for a change request from that time."),
    "no-owner": (
        "The owner of {who} may have left or changed teams, and nobody took over.",
        "Check the staff changes around the time {who} lost its owner, and ask its last known team."),
    "orphaned-account": (
        "{who} may have been overlooked when its application was retired.",
        "Find out which jobs still use {who} before anyone switches it off."),
    "inherited-excess": (
        "{who} may hold this only because its parent passes on everything it has, not because the job needs it.",
        "Compare the job of {who} with what it received, and look at the settings of the delegation."),
    "excess-permission": (
        "This permission may have been given to {who} to solve an urgent problem and never taken back.",
        "Find out who gave {who} this permission, when, and for which task."),
    "expired-approval": (
        "The task may still be going on, and renewing the approval was simply forgotten.",
        "Ask the approver whether {who} still needs this."),
    "undeclared-link": (
        "This link could be a real dependency that nobody wrote down, or only a coincidence of jobs running at the same time.",
        "Ask the owners of both sides whether they know of this link, and compare it with the job schedules."),
    "undocumented-link": (
        "This connection may have been set up during a change that nobody documented.",
        "Look for the change request behind this connection, and ask who needed it."),
    "unapproved-use": (
        "This use may be part of the regular job, and only the paperwork is missing.",
        "Compare the times of these uses with the schedule of known jobs."),
    "ungoverned-owner-change": (
        "The handover of {who} may have been agreed in person and never recorded.",
        "Ask the previous and the new owner of {who} for the agreement."),
    "expired-credential": (
        "Nobody may be checking expiry dates for the credentials of {who}.",
        "Find out which job still uses this credential, and why the system accepts it."),
    "dormant-credential": (
        "This credential could belong to a task that has ended.",
        "Ask the owner of {who} whether anything still needs this credential."),
    "unregistered-application": (
        "This application may be a new system that was never entered in the registry.",
        "Ask those who call it who runs it, and since when."),
    "unclear-owner": (
        "The registered owner of {who} may have left, or was entered by mistake.",
        "Find out who really answers for {who} today."),
    "credential-misuse": (
        "Somebody may have reused a credential that already worked instead of requesting one for {who}.",
        "Look at how {who} is configured, and find out where it gets this credential from."),
    "runtime-mismatch": (
        "This copy may have been started by hand and never entered in the inventory.",
        "Find out who started this copy, and on which machine it runs."),
    "unexpected-connection": (
        "Access may have been set up directly in the application, past the registry.",
        "Look at the permissions inside the application, and ask who set them for {who}."),
    "circular-trust": (
        "Two teams may each have set up a delegation without knowing of the other one.",
        "Ask both sides which of these delegations is really needed."),
    "deep-delegation": (
        "Each step may have made sense alone, without anyone looking at the whole chain.",
        "Go through the chain step by step, and ask whether each one is still needed."),
    "authority-expansion": (
        "The service that issues tokens may not check what the issuer holds itself.",
        "Check how this token could be issued, and whether other tokens have the same problem."),
    "permission-accumulation": (
        "Each permission may have been a small, reasonable request, and nobody looked at the sum.",
        "Look for the requests behind these permissions, and ask which of them {who} still needs."),
    "self-approval": (
        "The approval process may not prevent people from approving their own requests.",
        "Ask somebody else with authority to review what {who} approved for itself."),
}
SAME = {"unregistered": "unregistered-identity", "unapproved-permission": "excess-permission",
        "excessive-delegation": "inherited-excess", "undeclared-delegation": "undocumented-link"}


def _ideas(dossier: Dossier, which: int, kind: str) -> list[Statement]:
    """One sentence per kind of problem, resting on every fact that shows this problem."""
    groups: dict[str, list[Fact]] = {}
    for f in dossier.facts:
        rule = SAME.get(f.rule, f.rule)
        if rule in IDEAS:
            groups.setdefault(rule, []).append(f)
    return [Statement(IDEAS[rule][which].format(who=dossier.about), kind, tuple(f.id for f in facts[:4]))
            for rule, facts in groups.items()]


def write(task: str, dossier: Dossier) -> list[Statement]:
    if task == "hypotheses":
        return _ideas(dossier, 0, "hypothesis")
    if task == "next-evidence":
        return _ideas(dossier, 1, "next-step")
    out = [Statement(f.text, "fact", (f.id,)) for f in dossier.facts if f.key]
    fix = next((f for f in dossier.facts if f.rule == "recommendation"), None)
    if task in ("briefing", "trade-offs") and fix:
        advice = "Ask the owners of everything this fix touches before anyone carries it out."
        out.append(Statement(advice, "next-step", (fix.id,)))
    return out
