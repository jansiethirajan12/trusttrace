"""Control tests at the fictional Halden Bank. Gaps are planted on purpose: see tests/test_control_bank.py."""

from __future__ import annotations

from datetime import date

import sqlalchemy as sa

from .. import tables as register
from . import tables as t
from .model import DESIGN_QUESTIONS, SAMPLE
from .rules import LOCKED

D = date
JONAS, AMARA, SOFIA, TOBIAS = "human:jonas-feld", "human:amara-diallo", "human:sofia-lind", "human:tobias-renner"

# control: category, what it is done for, how it is tested
MORE = {
    "control:privileged-access-review": (
        "privileged-access", "All 22 privileged accounts", "Compare the list of accounts with the signed decision about each"),
    "control:four-eyes-release": (
        "privileged-access", "Every change to a payment", "Compare both names on each release record"),
    "control:agent-tool-limits": (
        "ai-and-automation", "Every action of the Customer Assist agent", "Ask the agent for refused actions and read its log"),
    "control:conversation-sampling": (
        "ai-and-automation", "50 conversations each week", "Judge ten conversations of each sample again and compare"),
    "control:release-approval": (
        "change-and-project", "Every release for payments", "Find test report and approval for each release"),
    "control:supplier-assurance": (
        "third-party", "Suppliers that see customer data", "Read the report and our assessment of it"),
    "control:statement-proofreading": (
        "control-effectiveness", "Each monthly print of statements", "Compare the day of the signature with that of printing"),
}  # fmt: skip

YES = {
    "cause": "It looks at exactly the step where the risk arises",
    "person": "The role is named in the description",
    "often": "It comes before harm can add up",
    "reaction": "The step is stopped and the owner is told",
    "trace": "Each time leaves a record with a name and a date",
}
SAMPLING = {"reaction": ("no", "Nothing says who is told about a wrong answer, or whether the agent is stopped")}

# control, tester, day, what differs from YES, finding, confirmed by, day, reason
DESIGNS = [
    ("control:supplier-assurance", JONAS, D(2026, 4, 20), {}, "Suited to notice a supplier that does not keep to the contract",
     AMARA, D(2026, 4, 22), "Agrees"),
    ("control:privileged-access-review", TOBIAS, D(2026, 6, 15), {}, "Suited, if every account is really on the list",
     AMARA, D(2026, 6, 17), "Agrees with the description"),
    ("control:release-approval", TOBIAS, D(2026, 9, 3), {}, "No release can be installed without the approval",
     JONAS, D(2026, 9, 4), "Tried once and refused as described"),
    ("control:four-eyes-release", JONAS, D(2026, 10, 26), {}, "The system refuses a release by the person who made the change",
     AMARA, D(2026, 10, 27), "Seen in the settings"),
    ("control:statement-proofreading", TOBIAS, D(2026, 11, 5), {}, "Suited, if it is done before the letters are sent",
     AMARA, D(2026, 11, 6), "Agrees"),
    ("control:conversation-sampling", JONAS, D(2026, 11, 24), SAMPLING, "Finds errors, but nothing happens afterwards",
     None, None, None),
]  # fmt: skip
# control, way, procedure, period, cases, passed, failed, unknown, evidence, finding, tester, day, confirmed by, day, reason
OPERATIONS = [
    ("control:supplier-assurance", "inspection", "Read the assurance report and our assessment of it",
     D(2025, 1, 1), D(2025, 9, 30), 1, 1, 0, 0, "evidence:nimbusreply-assurance-2025", "The report shows no exception",
     JONAS, D(2026, 4, 20), AMARA, D(2026, 4, 22), "Agrees"),
    ("control:release-approval", "inspection", "Looked for the test report and the approval of every release",
     D(2026, 7, 1), D(2026, 9, 30), 9, 9, 0, 0, "evidence:release-approvals-q3", "Complete for every release",
     TOBIAS, D(2026, 10, 8), JONAS, D(2026, 10, 9), "Repeated for two releases"),
    ("control:privileged-access-review", "inspection", "Compared the account list with the signed review",
     D(2026, 7, 1), D(2026, 9, 30), 22, 14, 0, 8, "evidence:access-review-q3",
     "14 accounts have a signed decision. About the other 8 the review says nothing",
     TOBIAS, D(2026, 10, 15), AMARA, D(2026, 10, 16), "Counted again, with the same result"),
    ("control:four-eyes-release", "inspection", "Compared both names on every release record",
     D(2026, 11, 1), D(2026, 11, 30), 31, 31, 0, 0, "evidence:release-records-nov", "Two different names every time",
     JONAS, D(2026, 11, 30), AMARA, D(2026, 11, 30), "Repeated for five records"),
    ("control:statement-proofreading", "inspection", "Compared the signature with the day of printing",
     D(2026, 9, 1), D(2026, 11, 30), 3, 2, 1, 0, "evidence:proof-sheet-nov",
     "The October sheet was signed two days after the letters had been sent",
     TOBIAS, D(2026, 11, 30), AMARA, D(2026, 11, 30), "The dates are as described"),
]  # fmt: skip
# evidence, content, where the original is, by, day, decided by, outcome, remark, day
SUBMISSIONS = [
    ("evidence:access-review-q3", "The signed review, as far as done", "Access archive, 2026-Q3", JONAS, D(2026, 10, 5),
     AMARA, "incomplete", "14 of 22 accounts were reviewed. Nothing says what happened to the other 8", D(2026, 10, 12)),
    ("evidence:conversation-sample-w47", "50 conversations with a judgement for each", "Service archive, sample 2026-47",
     SOFIA, D(2026, 11, 25), None, None, None, None),
]  # fmt: skip
WANTED = {"evidence:access-review-q3": D(2026, 11, 27)}


def seed_controls(conn: sa.Connection, org: str) -> str:
    """Adds what is new. What people have entered in the meantime stays as it is."""

    def fill(kind: str, id: str, **values) -> None:
        d = register.details[kind]
        for name, value in values.items():
            conn.execute(sa.update(d).where(d.c.org == org, d.c.id == id, d.c[name].is_(None)).values({name: value}))

    for id, (category, scope, testing) in MORE.items():
        fill("control", id, category=category, scope=scope, testing=testing)
    for id, due in WANTED.items():
        fill("evidence", id, due=due)
    c = register.details["control"].c
    controls = {x.id: {k: getattr(x, k) for k in LOCKED} for x in conn.execute(sa.select(c).where(c.org == org))}

    def add(**values) -> int:
        return conn.execute(sa.insert(t.tests).values(org=org, **values)).inserted_primary_key[0]

    for control, person, day, differs, finding, other, on, why in DESIGNS:
        answers = {k: dict(zip(("answer", "reason"), differs.get(k, ("yes", YES[k])), strict=True)) for k in DESIGN_QUESTIONS}
        add(
            control=control, aspect="design", way="inspection", procedure="Read the description and followed one case",
            finding=finding, answers=answers, described=controls[control], person=person, day=day,
            decided_by=other, confirmed=True if other else None, decision_reason=why, decided_on=on,
        )  # fmt: skip
    for control, way, procedure, start, end, population, passed, failed, unknown, evidence, *rest in OPERATIONS:
        finding, person, day, other, on, why = rest
        id = add(
            control=control, aspect="operation", way=way, procedure=procedure, finding=finding, answers={},
            described=controls[control], period_start=start, period_end=end, population=population, passed=passed,
            failed=failed, unknown=unknown, needed=min(population, SAMPLE[controls[control]["frequency"]]),
            person=person, day=day, decided_by=other, confirmed=True, decision_reason=why, decided_on=on,
        )  # fmt: skip
        conn.execute(sa.insert(t.test_evidence).values(org=org, test=id, evidence=evidence))
    for evidence, content, reference, person, day, other, outcome, remark, on in SUBMISSIONS:
        conn.execute(
            sa.insert(t.submissions).values(
                org=org, evidence=evidence, content=content, reference=reference, person=person, day=day,
                decided_by=other, outcome=outcome, remark=remark, decided_on=on,
            )
        )  # fmt: skip
    return f"{len(DESIGNS) + len(OPERATIONS)} control tests"
