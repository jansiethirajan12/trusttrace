"""Risk assessments at the fictional Halden Bank. Gaps are planted on purpose: see tests/test_risk_bank.py."""

from __future__ import annotations

from dataclasses import asdict
from datetime import date

import sqlalchemy as sa

from .. import tables as register
from . import tables as t
from .method import EXAMPLE, Judged, Method, rate

D = date
# The first version was more generous about data protection and privileged access. Some ratings still come from it
FIRST = {**EXAMPLE, "appetite": dict.fromkeys(EXAMPLE["appetite"], "moderate")}
METHODS = [
    (1, FIRST, D(2026, 1, 12), "The first method of the bank"),
    (2, EXAMPLE, D(2026, 9, 14), "Lower limits for data protection and privileged access, after the yearly look at the method"),
]
JONAS, AMARA, SOFIA, HENRIK = "human:jonas-feld", "human:amara-diallo", "human:sofia-lind", "human:henrik-solberg"
KATYA, LUKAS, TOBIAS, MAREK = "human:katya-moreno", "human:lukas-brandt", "human:tobias-renner", "human:marek-dvorak"
UNSHOWN = ("not-shown", "")

# key: risk, method, by, day, scenario, likelihood with reason, impact (customers, money, law, operations) with reason,
#      controls, confirmed by, day, reason
ASSESSMENTS = {
    "disclosure": (
        "risk:customer-data-disclosure",
        1,
        LUKAS,
        D(2026, 5, 11),
        "NimbusReply keeps conversations longer than agreed, and somebody reads them",
        3,
        "Suppliers of this kind had two known cases in three years",
        (3, 2, 4, 1),
        "The authority would have to be told",
        {"control:supplier-assurance": ("effective", "The assurance report 2025 shows no exception")},
        SOFIA,
        D(2026, 5, 18),
        "Agrees with what the supplier told us",
    ),
    "messages": (
        "risk:messaging-outage",
        2,
        LUKAS,
        D(2026, 9, 21),
        "CallBridge is down for an afternoon, and no customer can confirm a payment",
        4,
        "It happened once in each of the last two years",
        (3, 2, 1, 3),
        "Many customers wait, but nothing is lost",
        {},
        SOFIA,
        D(2026, 9, 22),
        "Matches our experience",
    ),
    "release": (
        "risk:release-error",
        2,
        TOBIAS,
        D(2026, 10, 12),
        "A version with an error in rounding reaches payments on a Friday evening",
        3,
        "One faulty version in two years was stopped late",
        (3, 3, 2, 4),
        "Payments would stop for a day",
        {"control:release-approval": ("effective", "All 9 releases of the quarter had a test report and an approval")},
        KATYA,
        D(2026, 10, 14),
        "Agrees with the records of the quarter",
    ),
    "privileged-first": (
        "risk:privileged-misuse",
        2,
        JONAS,
        D(2026, 10, 19),
        "An administrator changes the account number of a payment in the database",
        3,
        "The way is open, and only few people know it",
        (3, 4, 4, 3),
        "A single large payment would be enough",
        {"control:privileged-access-review": UNSHOWN, "control:four-eyes-release": UNSHOWN},
        AMARA,
        D(2026, 10, 20),
        "Both controls exist only on paper so far",
    ),
    "agent": (
        "risk:agent-excess-access",
        2,
        JONAS,
        D(2026, 11, 10),
        "A customer talks the agent into changing contact data, and then into a refund",
        4,
        "The agent can do it today, and manipulating such agents is well known",
        (4, 4, 4, 2),
        "Customers, money and personal data are all within its reach",
        {"control:conversation-sampling": UNSHOWN},
        AMARA,
        D(2026, 11, 12),
        "The rights were checked and are as described",
    ),
    "cloud": (
        "risk:cloud-concentration",
        2,
        HENRIK,
        D(2026, 11, 27),
        "Ostra Cloud loses its main site, and Payments Hub and Fraud Screen stop together",
        2,
        "No such case is known at Ostra Cloud, but others had them",
        (5, 4, 4, 5),
        "No payments at all",
        {},
        None,
        None,
        None,
    ),
    "privileged": (
        "risk:privileged-misuse",
        2,
        JONAS,
        D(2026, 11, 30),
        "An administrator changes the account number of a payment in the database",
        3,
        "The way is still open",
        (3, 4, 4, 3),
        "A single large payment would be enough",
        {
            "control:privileged-access-review": UNSHOWN,
            "control:four-eyes-release": ("effective", "All 31 changes in November carry two different names"),
        },
        AMARA,
        D(2026, 11, 30),
        "The records of November were accepted",
    ),
}
# on assessment, kind, plan, until, proposed by, day, agreed by, day, reason, actions (what, who, due)
TREATMENTS = [
    (
        "messages",
        "accept",
        "A second provider costs more than an afternoon without messages. We look again in November",
        D(2026, 11, 20),
        SOFIA,
        D(2026, 9, 22),
        AMARA,
        D(2026, 9, 23),
        "For this time only",
        [],
    ),
    (
        "privileged-first",
        "reduce",
        "Show that both controls work, and close the direct way into the database",
        None,
        HENRIK,
        D(2026, 10, 22),
        AMARA,
        D(2026, 10, 26),
        "Both steps are needed",
        [
            ("Review the 8 privileged accounts that were left out", JONAS, D(2026, 11, 27)),
            ("Replace direct database access with a correction screen", MAREK, D(2027, 3, 31)),
        ],
    ),
]
STATUS = {
    "risk:customer-data-disclosure": "assessed",
    "risk:messaging-outage": "accepted",
    "risk:release-error": "assessed",
    "risk:privileged-misuse": "in-treatment",
    "risk:agent-excess-access": "assessed",
}


def seed_risks(conn: sa.Connection, org: str, by: str) -> str:
    def add(table: sa.Table, **values) -> int:
        return conn.execute(sa.insert(table).values(org=org, **values)).inserted_primary_key[0]

    methods, ids, ratings = {}, {}, {}
    for version, body, day, reason in METHODS:
        conn.execute(sa.insert(t.methods).values(org=org, version=version, body=body, made_by=by, made_on=day, reason=reason))
        methods[version] = Method(version, body)
    c = register.details["control"].c
    nature = dict(conn.execute(sa.select(c.id, c.nature).where(c.org == org)).all())
    k = register.records.c
    names = dict(conn.execute(sa.select(k.id, k.name).where(k.org == org)).all())
    d = register.details["risk"].c
    category = dict(conn.execute(sa.select(d.id, d.category).where(d.org == org)).all())
    for key, (
        risk,
        version,
        person,
        day,
        scenario,
        likely,
        why_likely,
        impacts,
        why_impact,
        controls,
        other,
        on,
        why,
    ) in ASSESSMENTS.items():
        judged = [Judged(id, names[id], nature[id], *said) for id, said in controls.items()]
        areas = dict(zip(EXAMPLE["areas"], impacts, strict=True))
        found = rate(methods[version], likely, areas, judged)
        ratings[key] = found.residual
        ids[key] = add(
            t.assessments,
            risk=risk,
            method=version,
            category=category[risk],
            scenario=scenario,
            likelihood=likely,
            likelihood_reason=why_likely,
            impacts=areas,
            impact_reason=why_impact,
            controls=[asdict(x) for x in judged],
            inherent=found.inherent,
            residual=found.residual,
            likelihood_after=found.likelihood,
            impact_after=found.impact,
            why=list(found.why),
            person=person,
            day=day,
            decided_by=other,
            confirmed=True if other else None,
            decision_reason=why,
            decided_on=on,
        )
    for key, kind, plan, until, person, day, other, on, why, actions in TREATMENTS:
        id = add(
            t.treatments,
            risk=ASSESSMENTS[key][0],
            assessment=ids[key],
            rating=ratings[key],
            kind=kind,
            plan=plan,
            until=until,
            proposed_by=person,
            proposed_on=day,
            decided_by=other,
            agreed=True,
            decision_reason=why,
            decided_on=on,
        )
        for what, owner, due in actions:
            add(t.actions, treatment=id, what=what, owner=owner, due=due)
    for risk, status in STATUS.items():
        conn.execute(sa.update(register.records).where(k.org == org, k.id == risk).values(status=status))
    conn.execute(
        sa.update(register.details["risk"])
        .where(d.org == org, d.id == "risk:messaging-outage")
        .values(accepted_until=D(2026, 11, 20))
    )
    return f"{len(ASSESSMENTS)} risk assessments, {len(METHODS)} versions of the method"
