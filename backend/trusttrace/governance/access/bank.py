"""Access at the fictional Halden Bank. Gaps are planted on purpose; tests/test_access_bank.py holds the list of them.

Two stories run through it. Priya Nair may move from Payments to Technology Operations. And the Customer Assist agent
received two halves of a payment from two people, who knew nothing of each other.
"""

from __future__ import annotations

from datetime import date, timedelta

import sqlalchemy as sa

from . import tables as t

# id: (label, far-reaching, duty)
PERMISSIONS = {
    "app:payments-hub#create-payment": ("Create a payment", False, "payment-create"),
    "app:payments-hub#release-payment": ("Release a payment", False, "payment-release"),
    "app:payments-hub#view-payments": ("See payments", False, None),
    "app:payments-hub#administer": ("Administer the Payments Hub", True, None),
    "app:payments-hub#install-version": ("Install a new version of the Payments Hub", True, "release-install"),
    "app:core-ledger#view-ledger": ("See accounts and bookings", False, None),
    "app:core-ledger#post-booking": ("Book released payments", False, None),
    "app:core-ledger#correct-booking": ("Correct a booking", True, "ledger-correct"),
    "app:core-ledger#administer-database": ("Administer the ledger database", True, "ledger-administer"),
    "app:customer-profile#view-customer": ("See customer data", False, None),
    "app:customer-profile#change-contact": ("Change contact data of customers", False, None),
    "app:customer-assist#answer": ("Answer customers", False, None),
    "app:customer-assist#deliver-messages": ("Deliver messages to customers", False, None),
    "app:customer-assist#support": ("Support the Customer Assist application", False, None),
    "app:customer-assist#install-version": ("Install a new version of Customer Assist", True, "release-install"),
    "app:fraud-screen#check-payment": ("Have a payment checked for fraud", False, None),
    "app:access-vault#check-out": ("Check out a password for approved work", False, None),
    "app:access-vault#grant-access": ("Give access to others", True, "access-grant"),
    "app:access-vault#view-accounts": ("See who has which access", False, None),
    "app:report-archive#read-reports": ("Read old reports", False, None),
}
PEOPLE, EMPLOYEES = ["employee", "contractor"], ["employee"]
# id: (name, purpose, department, types, owner, included, eligible for a limited time)
ROLES = {
    "role:payment-operations": (
        "Payment operations",
        "Enter payments and answer questions about them",
        "Payments",
        PEOPLE,
        "human:katya-moreno",
        ["app:payments-hub#create-payment", "app:core-ledger#view-ledger", "app:customer-profile#view-customer"],
        [],
    ),
    "role:payment-release": (
        "Payment release",
        "Check and release payments that others entered",
        "Payments",
        EMPLOYEES,
        "human:elin-sandvik",
        ["app:payments-hub#release-payment", "app:payments-hub#view-payments"],
        [],
    ),
    "role:platform-operations": (
        "Platform operations",
        "Keep the platforms running",
        "Technology Operations",
        PEOPLE,
        "human:henrik-solberg",
        ["app:core-ledger#view-ledger", "app:access-vault#check-out"],
        ["app:payments-hub#administer", "app:core-ledger#administer-database", "app:core-ledger#correct-booking"],
    ),
    "role:customer-service": (
        "Customer service",
        "Help customers and keep their contact data correct",
        "Customer Service",
        PEOPLE,
        "human:sofia-lind",
        ["app:customer-profile#view-customer", "app:customer-profile#change-contact"],
        [],
    ),
    "role:access-governance": (
        "Access governance",
        "Check who has which access",
        "Information Security",
        EMPLOYEES,
        "human:amara-diallo",
        ["app:access-vault#view-accounts"],
        ["app:access-vault#grant-access"],
    ),
}
# id: (name, duty, duty, why)
CONFLICTS = {
    "create-and-release": (
        "Nobody creates and releases payments",
        "payment-create",
        "payment-release",
        "One person or agent alone could invent a payment and send it off.",
    ),
    "correct-and-administer": (
        "Nobody corrects bookings and administers the ledger database",
        "ledger-correct",
        "ledger-administer",
        "One person alone could change a booking and remove the traces.",
    ),
}
D = date
# identity, role or permission, since, approved by, last used
STANDING = [
    ("human:priya-nair", "role:payment-operations", D(2026, 2, 2), "human:katya-moreno", D(2026, 11, 30)),
    ("human:priya-nair", "app:payments-hub#release-payment", D(2026, 7, 6), "human:elin-sandvik", D(2026, 8, 14)),
    ("human:katya-moreno", "role:payment-release", D(2026, 1, 12), "human:elin-sandvik", D(2026, 11, 30)),
    ("human:henrik-solberg", "role:platform-operations", D(2026, 1, 12), "human:jonas-feld", D(2026, 11, 27)),
    ("human:marek-dvorak", "role:platform-operations", D(2026, 3, 2), "human:henrik-solberg", D(2026, 11, 30)),
    ("human:marek-dvorak", "app:core-ledger#administer-database", D(2026, 3, 2), "human:henrik-solberg", D(2026, 11, 28)),
    ("human:marek-dvorak", "app:payments-hub#administer", D(2026, 10, 5), None, D(2026, 11, 19)),
    ("human:sofia-lind", "role:customer-service", D(2026, 1, 12), "human:elin-sandvik", D(2026, 11, 30)),
    ("human:jonas-feld", "role:access-governance", D(2026, 1, 12), "human:amara-diallo", D(2026, 11, 30)),
    ("human:nora-aziz", "app:report-archive#read-reports", D(2026, 1, 12), "human:elin-sandvik", D(2026, 7, 30)),
    ("svc:payments-hub", "app:core-ledger#post-booking", D(2026, 9, 1), "human:katya-moreno", D(2026, 11, 30)),
    ("svc:payments-hub", "app:fraud-screen#check-payment", D(2026, 9, 1), "human:elin-sandvik", D(2026, 11, 30)),
    ("svc:customer-assist", "app:customer-profile#view-customer", D(2026, 10, 1), "human:elin-sandvik", D(2026, 11, 30)),
    ("svc:callbridge-api", "app:customer-assist#deliver-messages", D(2026, 10, 1), "human:sofia-lind", D(2026, 11, 29)),
    ("wl:release-runner", "app:payments-hub#install-version", D(2026, 9, 21), "human:katya-moreno", D(2026, 11, 24)),
    ("wl:release-runner", "app:customer-assist#install-version", D(2026, 9, 21), "human:sofia-lind", D(2026, 11, 25)),
    ("agent:customer-assist", "app:customer-assist#answer", D(2026, 10, 12), "human:sofia-lind", D(2026, 11, 30)),
    ("agent:customer-assist", "app:customer-profile#view-customer", D(2026, 10, 12), "human:sofia-lind", D(2026, 11, 30)),
    ("agent:customer-assist", "app:customer-profile#change-contact", D(2026, 10, 12), "human:sofia-lind", D(2026, 10, 30)),
]
# giver, receiver, permission, since, reason
PASSED = [
    (
        "human:priya-nair",
        "agent:customer-assist",
        "app:payments-hub#create-payment",
        D(2026, 10, 20),
        "The agent prepares refunds in the test",
    ),
    (
        "human:katya-moreno",
        "agent:customer-assist",
        "app:payments-hub#release-payment",
        D(2026, 11, 9),
        "The agent sends small refunds without waiting, in the test",
    ),
]
# person: line manager
MANAGERS = {
    "human:katya-moreno": "human:elin-sandvik",
    "human:priya-nair": "human:katya-moreno",
    "human:marek-dvorak": "human:henrik-solberg",
    "human:tobias-renner": "human:henrik-solberg",
    "human:jonas-feld": "human:amara-diallo",
    "human:lukas-brandt": "human:amara-diallo",
}
# Application access that the register has to know about. The rest is part of bank.py
USES = [
    ("human:katya-moreno", "app:payments-hub"),
    ("human:jonas-feld", "app:access-vault"),
    ("human:nora-aziz", "app:report-archive"),
]


def seed_access(conn: sa.Connection, org: str) -> str:
    def add(table: sa.Table, **values) -> int:
        return conn.execute(sa.insert(table).values(org=org, **values)).inserted_primary_key[0]

    def what(id: str) -> dict:
        return {"role": id, "permission": None} if id.startswith("role:") else {"role": None, "permission": id}

    for id, (label, privileged, duty) in PERMISSIONS.items():
        add(t.permissions, id=id, app=id.split("#")[0], label=label, privileged=privileged, duty=duty)
    for id, (name, purpose, department, types, owner, included, eligible) in ROLES.items():
        add(t.roles, id=id, name=name, purpose=purpose, department=department, types=types, owner=owner)
        for permission in (*included, *eligible):
            add(t.role_permissions, role=id, permission=permission, included=permission in included)
    for id, (name, first, second, why) in CONFLICTS.items():
        add(t.conflicts, id=id, name=name, first=first, second=second, why=why)
    given = {}
    for identity, id, since, approver, used in STANDING:
        why = "Holiday cover" if id.endswith("release-payment") else "Needed for the job"
        given[identity, id] = add(
            t.access,
            identity=identity,
            **what(id),
            basis="standing",
            since=since,
            reason=why,
            approved_by=approver,
            last_used=used,
        )
    given["human:oliver-kent", "support"] = add(
        t.access,
        identity="human:oliver-kent",
        **what("app:customer-assist#support"),
        basis="temporary",
        since=D(2026, 11, 2),
        until=D(2027, 1, 1),
        reason="Support during the test",
        approved_by="human:sofia-lind",
        last_used=D(2026, 11, 26),
    )
    for giver, receiver, permission, since, reason in PASSED:
        add(t.passed, giver=giver, receiver=receiver, permission=permission, since=since, reason=reason)

    # An emergency last week that nobody has looked at, and a request that waits for two people
    fix = {
        "identity": "human:henrik-solberg",
        **what("app:core-ledger#correct-booking"),
        "basis": "emergency",
        "until": D(2026, 11, 25),
        "reason": "A wrong booking stopped the daily settlement",
    }
    emergency = add(t.requests, **fix, requested_by="human:henrik-solberg", status="open", made_on=D(2026, 11, 24))
    add(t.access, **fix, since=D(2026, 11, 24), request=emergency, last_used=D(2026, 11, 24))
    add(
        t.requests,
        identity="human:henrik-solberg",
        **what("app:payments-hub#administer"),
        basis="temporary",
        until=D(2026, 12, 15),
        reason="Prepare the go-live of the Payments Hub",
        requested_by="human:henrik-solberg",
        status="open",
        made_on=D(2026, 11, 30),
    )

    review = add(
        t.reviews,
        name="Privileged access Q4 2026, payment systems",
        scope="privileged",
        due=D(2026, 11, 30),
        opened_on=D(2026, 11, 2),
    )
    runner = "wl:release-runner"
    for identity, id, person, reason in (
        (runner, "app:payments-hub#install-version", "human:katya-moreno", "Every release needs it"),
        (runner, "app:customer-assist#install-version", "human:sofia-lind", "Needed until the go-live"),
        ("human:marek-dvorak", "app:core-ledger#administer-database", None, None),
        ("human:marek-dvorak", "app:payments-hub#administer", None, None),
    ):
        add(
            t.review_items,
            review=review,
            access=given[identity, id],
            identity=identity,
            person=person,
            reason=reason,
            keep=True if person else None,
            day=D(2026, 11, 2) + timedelta(days=9) if person else None,
        )
    return f"{len(given) + 1} access rights, {len(PASSED)} passed on, {len(ROLES)} roles"
