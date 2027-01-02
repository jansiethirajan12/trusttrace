"""Halden Bank, a fictional bank, in the middle of its project "Digital Payments Transformation".

Everything here is made up: people, systems, suppliers, controls and rules. No real bank works exactly like this.
The bank lives on one fixed day, 1 December 2026, so that its story stays true whenever somebody looks.
Gaps are planted on purpose. tests/test_governance_bank.py holds the list of them.
"""

from __future__ import annotations

from datetime import date

import sqlalchemy as sa

from . import store
from . import tables as t
from .access.bank import MANAGERS, USES, seed_access
from .access.tables import permissions
from .controls.bank import seed_controls
from .controls.tables import tests
from .risk.bank import seed_risks
from .risk.tables import methods

ID, TODAY = "halden-bank", date(2026, 12, 1)
LOADED = "Part of the fictional scenario"
BY = "scenario"

# id: (name, type, department, purpose, far-reaching rights, status)
IDENTITIES = {
    "human:elin-sandvik": ("Elin Sandvik", "employee", "Payments", "Head of Payments", False, "active"),
    "human:tobias-renner": ("Tobias Renner", "employee", "Change Delivery", "Project manager", False, "active"),
    "human:amara-diallo": ("Amara Diallo", "employee", "Technology Risk", "Technology risk officer", False, "active"),
    "human:jonas-feld": ("Jonas Feld", "employee", "Information Security", "Access governance specialist", False, "active"),
    "human:katya-moreno": ("Katya Moreno", "employee", "Payments", "Owner of payment applications", False, "active"),
    "human:henrik-solberg": (
        "Henrik Solberg",
        "employee",
        "Technology Operations",
        "Head of platform operations",
        True,
        "active",
    ),
    "human:priya-nair": ("Priya Nair", "employee", "Payments", "Payment operations analyst", False, "active"),
    "human:lukas-brandt": ("Lukas Brandt", "employee", "Third-Party Management", "Supplier manager", False, "active"),
    "human:sofia-lind": ("Sofia Lind", "employee", "Customer Service", "Head of customer service", False, "active"),
    "human:marek-dvorak": ("Marek Dvorak", "contractor", "Technology Operations", "Database administrator", True, "active"),
    "human:nora-aziz": ("Nora Aziz", "employee", "Technology Operations", "Former owner of reporting systems", False, "left"),
    "human:oliver-kent": ("Oliver Kent", "third-party", None, "Support engineer of NimbusReply", False, "active"),
    "svc:payments-hub": ("Payments Hub account", "application", "Payments", "Runs the Payments Hub", True, "active"),
    "svc:customer-assist": (
        "Customer Assist account",
        "service-account",
        "Customer Service",
        "Runs the Customer Assist application",
        False,
        "active",
    ),
    "svc:callbridge-api": (
        "CallBridge API key",
        "api",
        "Customer Service",
        "Lets CallBridge deliver messages",
        False,
        "active",
    ),
    "svc:report-export": (
        "Report export account",
        "service-account",
        "Technology Operations",
        "Nightly exports of old reports",
        False,
        "active",
    ),
    "wl:release-runner": ("Release runner", "machine", "Technology Operations", "Installs new versions", True, "active"),
    "agent:customer-assist": (
        "Customer Assist agent",
        "ai-agent",
        "Customer Service",
        "Answers customers about their payments",
        False,
        "active",
    ),
}

# id: (name, purpose, criticality, data, hosting, status)
APPLICATIONS = {
    "app:payments-hub": (
        "Payments Hub",
        "Accepts, checks and releases customer payments",
        "critical",
        "restricted",
        "private-cloud",
        "testing",
    ),
    "app:customer-assist": (
        "Customer Assist",
        "AI support for customers with payment questions",
        "high",
        "confidential",
        "vendor-hosted",
        "in-development",
    ),
    "app:core-ledger": (
        "Core Ledger",
        "Keeps the balance of every account",
        "critical",
        "restricted",
        "own-data-centre",
        "production",
    ),
    "app:customer-profile": (
        "Customer Profile",
        "Names, contacts and preferences of customers",
        "high",
        "confidential",
        "private-cloud",
        "production",
    ),
    "app:fraud-screen": (
        "Fraud Screen",
        "Stops suspicious payments",
        "critical",
        "confidential",
        "private-cloud",
        "production",
    ),
    "app:access-vault": (
        "Access Vault",
        "Gives out and records privileged access",
        "critical",
        "restricted",
        "own-data-centre",
        "production",
    ),
    "app:report-archive": ("Report Archive", "Old management reports", "low", "internal", "own-data-centre", "production"),
}
SERVICES = {
    "service:customer-payments": ("Customer payments", "Customers can pay and be paid", "critical"),
    "service:daily-settlement": ("Daily settlement", "Payments between banks are balanced each day", "critical"),
    "service:customer-support": ("Customer support", "Customers get help with their accounts", "high"),
}
THIRD_PARTIES = {
    "vendor:nimbusreply": ("NimbusReply", "Language model and hosting for Customer Assist", "high", "active"),
    "vendor:callbridge": ("CallBridge", "Delivers text messages and calls", "medium", "active"),
    "vendor:ostra-cloud": ("Ostra Cloud", "Private cloud for payment systems", "critical", "active"),
    "vendor:paperlane": ("Paperlane", "Printing of account statements", "low", "active"),
}
PROJECTS = {
    "project:digital-payments-transformation": (
        "Digital Payments Transformation",
        "Replaces the payment platform and adds AI support for customers",
        date(2027, 3, 1),
        "risk-assessment",
    ),
    "project:archive-retirement": (
        "Report Archive retirement",
        "Switches off the old report archive",
        date(2027, 6, 30),
        "initiation",
    ),
}

# id: (name, category, cause, event, impact, status)
RISKS = {
    "risk:agent-excess-access": (
        "AI agent can do more than it needs",
        "ai-and-automation",
        "The Customer Assist agent works with rights that were given for testing",
        "The agent, or somebody who steers it, changes or reveals customer data",
        "Wrong payments, disclosed data and loss of trust",
        "identified",
    ),
    "risk:privileged-misuse": (
        "Privileged access is misused",
        "privileged-access",
        "Administrators can change payment data directly",
        "A payment is changed without a second person",
        "Financial loss and wrong balances",
        "identified",
    ),
    "risk:customer-data-disclosure": (
        "Customer data reaches a third party",
        "data-protection",
        "Conversations with customers are processed by NimbusReply",
        "Personal data is stored or used outside the agreement",
        "Harm to customers and proceedings by the authority",
        "identified",
    ),
    "risk:messaging-outage": (
        "Messages to customers fail",
        "third-party",
        "All text messages go through CallBridge",
        "CallBridge is unavailable for hours",
        "Customers cannot confirm payments",
        "identified",
    ),
    "risk:release-error": (
        "A faulty version reaches payments",
        "change-and-project",
        "New versions are installed by one automatic runner",
        "An untested version is installed",
        "Payments stop or are processed twice",
        "identified",
    ),
    "risk:cloud-concentration": (
        "Critical payment systems share one cloud",
        "technology-dependency",
        "Payments Hub and Fraud Screen both run at Ostra Cloud",
        "Ostra Cloud fails as a whole",
        "No payments, and no check for fraud",
        "identified",
    ),
    "risk:dormant-accounts": (
        "Forgotten accounts are taken over",
        "identity-and-access",
        "Technical accounts are not reviewed",
        "An unused account is taken over without notice",
        "An unnoticed way into internal systems",
        "identified",
    ),
}

# id: (name, objective, nature, frequency, evidence needed, status)
CONTROLS = {
    "control:privileged-access-review": (
        "Privileged access review",
        "Only people who need it keep far-reaching rights",
        "detective",
        "quarterly",
        "A signed review of every privileged account for the quarter",
        "in-operation",
    ),
    "control:four-eyes-release": (
        "Two people release a payment change",
        "Nobody can change a payment alone",
        "preventive",
        "per-event",
        "Release records with two different names",
        "in-operation",
    ),
    "control:agent-tool-limits": (
        "Limits for what the agent may do",
        "The agent can read, but not change, payment data",
        "preventive",
        "continuous",
        "The settings of the agent and a test of refused actions",
        "proposed",
    ),
    "control:conversation-sampling": (
        "Sample check of agent conversations",
        "Wrong or revealing answers are noticed",
        "detective",
        "weekly",
        "The weekly sample with its result",
        "in-operation",
    ),
    "control:release-approval": (
        "Approval before a release",
        "Only tested versions are installed",
        "preventive",
        "per-event",
        "Test report and approval for each release",
        "in-operation",
    ),
    "control:supplier-assurance": (
        "Yearly supplier assessment",
        "Suppliers protect data as agreed",
        "detective",
        "yearly",
        "The supplier's assurance report, with our assessment of it",
        "in-operation",
    ),
    "control:statement-proofreading": (
        "Proofreading of account statements",
        "Printed statements are correct",
        "detective",
        "monthly",
        "The signed proof sheet",
        "in-operation",
    ),
}

# id: (name, description, from, to, counts until, remark, status)
EVIDENCE = {
    "evidence:access-review-q3": (
        "Access review Q3 2026",
        "Review of privileged accounts",
        date(2026, 7, 1),
        date(2026, 9, 30),
        None,
        "14 of 22 accounts were reviewed. Nothing says what happened to the other 8",
        "incomplete",
    ),
    "evidence:release-records-nov": (
        "Payment release records, November 2026",
        "Changes to payments with the names of both people",
        date(2026, 11, 1),
        date(2026, 11, 30),
        date(2027, 2, 28),
        "All 31 changes carry two different names",
        "accepted",
    ),
    "evidence:release-approvals-q3": (
        "Release approvals Q3 2026",
        "Test reports and approvals of 9 releases",
        date(2026, 7, 1),
        date(2026, 9, 30),
        date(2026, 12, 31),
        "Complete for all 9 releases",
        "accepted",
    ),
    "evidence:nimbusreply-assurance-2025": (
        "NimbusReply assurance report 2025",
        "Report about data protection at the supplier",
        date(2025, 1, 1),
        date(2025, 9, 30),
        date(2026, 10, 31),
        "Accepted for one year",
        "accepted",
    ),
    "evidence:conversation-sample-w47": (
        "Conversation sample, week 47",
        "50 conversations with the agent in its test",
        date(2026, 11, 16),
        date(2026, 11, 22),
        None,
        None,
        "submitted",
    ),
    "evidence:proof-sheet-nov": (
        "Proof sheet November 2026",
        "Signed check of printed statements",
        date(2026, 11, 1),
        date(2026, 11, 30),
        date(2027, 1, 31),
        "Signed and complete",
        "accepted",
    ),
}
# id: (name, description, severity, cause, due, status)
ISSUES = {
    "issue:incomplete-access-review": (
        "Privileged access review is incomplete",
        "The review for the third quarter leaves out 8 of 22 privileged accounts",
        "high",
        None,
        date(2026, 11, 30),
        "open",
    ),
    "issue:agent-test-rights": (
        "Agent still has its test rights",
        "The Customer Assist agent can change contact data, which it needs only in the test",
        "high",
        "Rights for the test were never given an end date",
        date(2026, 12, 15),
        "in-remediation",
    ),
}
# id: (name, justification, expires, requested by, approved by, status)
EXCEPTIONS = {
    "exception:shared-admin-account": (
        "Direct database access for administrators",
        "The old ledger offers no other way to correct faulty bookings",
        date(2026, 11, 15),
        "human:henrik-solberg",
        "human:amara-diallo",
        "approved",
    ),
    "exception:agent-without-limits": (
        "Agent test without technical limits",
        "The limits are delivered by NimbusReply in January",
        date(2027, 1, 31),
        "human:sofia-lind",
        "human:amara-diallo",
        "approved",
    ),
}

DECLARED = """
human:priya-nair uses app:payments-hub, app:core-ledger, app:customer-profile
human:henrik-solberg uses app:access-vault, app:core-ledger
human:marek-dvorak uses app:core-ledger, app:access-vault, app:payments-hub
human:sofia-lind uses app:customer-profile
human:oliver-kent uses app:customer-assist
human:oliver-kent works-for vendor:nimbusreply
svc:payments-hub uses app:core-ledger, app:fraud-screen
svc:customer-assist uses app:customer-profile
svc:callbridge-api uses app:customer-assist
wl:release-runner uses app:payments-hub, app:customer-assist
agent:customer-assist uses app:customer-assist, app:customer-profile, app:payments-hub
app:payments-hub runs-as svc:payments-hub
app:customer-assist runs-as svc:customer-assist
app:payments-hub supports service:customer-payments, service:daily-settlement
app:core-ledger supports service:customer-payments, service:daily-settlement
app:fraud-screen supports service:customer-payments
app:customer-assist supports service:customer-support
app:customer-profile supports service:customer-support
app:payments-hub needs app:core-ledger, app:fraud-screen, app:access-vault
app:customer-assist needs app:customer-profile, app:payments-hub
vendor:nimbusreply provides app:customer-assist
vendor:callbridge provides app:customer-assist
vendor:ostra-cloud provides app:payments-hub, app:fraud-screen
project:digital-payments-transformation changes app:payments-hub, app:customer-assist
project:digital-payments-transformation introduces agent:customer-assist, svc:customer-assist
project:digital-payments-transformation introduces svc:callbridge-api, svc:payments-hub
project:digital-payments-transformation involves vendor:nimbusreply, vendor:callbridge
project:archive-retirement changes app:report-archive
risk:agent-excess-access affects agent:customer-assist, app:customer-profile, app:payments-hub
risk:agent-excess-access affects project:digital-payments-transformation
risk:privileged-misuse affects app:core-ledger, service:customer-payments
risk:customer-data-disclosure affects app:customer-assist, vendor:nimbusreply
risk:messaging-outage affects vendor:callbridge, service:customer-payments
risk:release-error affects app:payments-hub, wl:release-runner
risk:cloud-concentration affects vendor:ostra-cloud, app:payments-hub, app:fraud-screen
risk:dormant-accounts affects svc:report-export
control:privileged-access-review mitigates risk:privileged-misuse, risk:dormant-accounts
control:privileged-access-review covers app:access-vault, app:core-ledger
control:four-eyes-release mitigates risk:privileged-misuse
control:four-eyes-release covers app:payments-hub
control:agent-tool-limits mitigates risk:agent-excess-access
control:agent-tool-limits covers app:customer-assist
control:conversation-sampling mitigates risk:agent-excess-access, risk:customer-data-disclosure
control:conversation-sampling covers app:customer-assist
control:release-approval mitigates risk:release-error
control:release-approval covers app:payments-hub, app:fraud-screen
control:supplier-assurance mitigates risk:customer-data-disclosure, risk:messaging-outage
evidence:access-review-q3 shows control:privileged-access-review
evidence:release-records-nov shows control:four-eyes-release
evidence:release-approvals-q3 shows control:release-approval
evidence:nimbusreply-assurance-2025 shows control:supplier-assurance
evidence:conversation-sample-w47 shows control:conversation-sampling
evidence:proof-sheet-nov shows control:statement-proofreading
issue:incomplete-access-review concerns control:privileged-access-review, risk:privileged-misuse
issue:agent-test-rights concerns app:customer-profile, risk:agent-excess-access
exception:shared-admin-account departs-from control:four-eyes-release
exception:shared-admin-account applies-to app:core-ledger
exception:shared-admin-account leaves-open risk:privileged-misuse
exception:shared-admin-account compensated-by control:privileged-access-review
exception:agent-without-limits departs-from control:agent-tool-limits
exception:agent-without-limits applies-to app:customer-assist
exception:agent-without-limits leaves-open risk:agent-excess-access
exception:agent-without-limits compensated-by control:conversation-sampling
"""
# Somebody noticed a pattern in the logs, but nobody confirmed what it means
GUESSED = [("svc:report-export", "uses", "app:customer-profile", "exports start shortly after the profile system is busy")]

# record: {role: owner}. Since 1 January 2026, or since the bank's records begin
OWNERS = {
    "app:payments-hub": {
        "business": "human:elin-sandvik",
        "application": "human:katya-moreno",
        "technical": "human:henrik-solberg",
    },
    "app:customer-assist": {
        "business": "human:sofia-lind",
        "application": "human:sofia-lind",
    },  # the technical owner is missing
    "app:core-ledger": {
        "business": "human:elin-sandvik",
        "application": "human:katya-moreno",
        "technical": "human:henrik-solberg",
    },
    "app:customer-profile": {
        "business": "human:sofia-lind",
        "application": "human:sofia-lind",
        "technical": "human:henrik-solberg",
    },
    "app:fraud-screen": {
        "business": "human:elin-sandvik",
        "application": "human:katya-moreno",
        "technical": "human:henrik-solberg",
    },
    "app:access-vault": {
        "business": "human:jonas-feld",
        "application": "human:jonas-feld",
        "technical": "human:henrik-solberg",
    },
    "app:report-archive": {
        "business": "human:elin-sandvik",
        "application": "human:nora-aziz",
        "technical": "human:henrik-solberg",
    },
    "service:customer-payments": {"business": "human:elin-sandvik"},
    "service:daily-settlement": {"business": "human:elin-sandvik"},
    "service:customer-support": {"business": "human:sofia-lind"},
    "vendor:nimbusreply": {"relationship": "human:lukas-brandt"},
    "vendor:callbridge": {"relationship": "human:lukas-brandt"},
    "vendor:ostra-cloud": {"relationship": "human:lukas-brandt"},
    "vendor:paperlane": {"relationship": "human:lukas-brandt"},
    "project:digital-payments-transformation": {"sponsor": "human:elin-sandvik", "manager": "human:tobias-renner"},
    "project:archive-retirement": {"sponsor": "human:elin-sandvik", "manager": "human:tobias-renner"},
    "risk:agent-excess-access": {"risk": "human:sofia-lind"},
    "risk:privileged-misuse": {"risk": "human:henrik-solberg"},
    "risk:customer-data-disclosure": {"risk": "human:sofia-lind"},
    "risk:messaging-outage": {"risk": "human:sofia-lind"},
    "risk:release-error": {"risk": "human:katya-moreno"},
    "risk:cloud-concentration": {"risk": "human:henrik-solberg"},
    "risk:dormant-accounts": {"risk": "human:jonas-feld"},
    "control:privileged-access-review": {"control": "human:jonas-feld"},
    "control:four-eyes-release": {"control": "human:katya-moreno"},
    "control:agent-tool-limits": {"control": "human:sofia-lind"},
    "control:conversation-sampling": {"control": "human:sofia-lind"},
    "control:release-approval": {"control": "human:henrik-solberg"},
    "control:supplier-assurance": {"control": "human:lukas-brandt"},
    "control:statement-proofreading": {"control": "human:sofia-lind"},
    "evidence:access-review-q3": {"evidence": "human:jonas-feld"},
    "evidence:release-records-nov": {"evidence": "human:katya-moreno"},
    "evidence:release-approvals-q3": {"evidence": "human:henrik-solberg"},
    "evidence:nimbusreply-assurance-2025": {"evidence": "human:lukas-brandt"},
    "evidence:conversation-sample-w47": {"evidence": "human:sofia-lind"},
    "evidence:proof-sheet-nov": {"evidence": "human:sofia-lind"},
    "issue:incomplete-access-review": {"issue": "human:jonas-feld"},
    "issue:agent-test-rights": {"issue": "human:sofia-lind"},
    "exception:shared-admin-account": {"risk": "human:henrik-solberg"},
    "exception:agent-without-limits": {"risk": "human:sofia-lind"},
    "svc:payments-hub": {"accountable": "human:katya-moreno"},
    "svc:customer-assist": {"accountable": "human:sofia-lind"},
    "svc:callbridge-api": {"accountable": "human:sofia-lind"},
    "wl:release-runner": {"accountable": "human:henrik-solberg"},
    "agent:customer-assist": {"accountable": "human:sofia-lind"},  # nobody answers for svc:report-export
}
START = date(2026, 1, 1)
# One real change of owner: record, role, new owner, day, reason, approved by
TRANSFERS = [
    (
        "app:core-ledger",
        "technical",
        "human:henrik-solberg",
        date(2026, 8, 1),
        "Nora Aziz left the bank at the end of July",
        "human:elin-sandvik",
    )
]


def _records():
    """Every record as (kind, id, name, status, values)."""
    for id, (name, type_, department, purpose, privileged, status) in IDENTITIES.items():
        yield (
            "identity",
            id,
            name,
            status,
            {"type": type_, "department": department, "purpose": purpose, "privileged": privileged},
        )
    for id, (name, purpose, criticality, data, hosting, status) in APPLICATIONS.items():
        yield (
            "application",
            id,
            name,
            status,
            {"purpose": purpose, "criticality": criticality, "data_class": data, "hosting": hosting},
        )
    for id, (name, text, criticality) in SERVICES.items():
        yield "service", id, name, "active", {"description": text, "criticality": criticality}
    for id, (name, text, criticality, status) in THIRD_PARTIES.items():
        yield "third-party", id, name, status, {"service": text, "criticality": criticality}
    for id, (name, text, go_live, status) in PROJECTS.items():
        yield "project", id, name, status, {"summary": text, "go_live": go_live}
    for id, (name, category, cause, event, impact, status) in RISKS.items():
        yield "risk", id, name, status, {"category": category, "cause": cause, "event": event, "impact": impact}
    for id, (name, objective, nature, frequency, needed, status) in CONTROLS.items():
        yield (
            "control",
            id,
            name,
            status,
            {"objective": objective, "nature": nature, "frequency": frequency, "evidence_needed": needed},
        )
    for id, (name, text, start, end, until, remark, status) in EVIDENCE.items():
        yield (
            "evidence",
            id,
            name,
            status,
            {"description": text, "period_start": start, "period_end": end, "valid_until": until, "remark": remark},
        )
    for id, (name, text, severity, cause, due, status) in ISSUES.items():
        yield "issue", id, name, status, {"description": text, "severity": severity, "cause": cause, "due": due}
    for id, (name, why, expires, asked, approved, status) in EXCEPTIONS.items():
        yield (
            "exception",
            id,
            name,
            status,
            {"justification": why, "expires": expires, "requested_by": asked, "approved_by": approved},
        )


def add_access(conn: sa.Connection) -> str | None:
    """Roles, access and reviews. Also for a bank that was stored before access governance existed: what people changed in it
    stays. Does nothing if it is there already."""
    if conn.scalar(sa.select(sa.func.count()).select_from(permissions).where(permissions.c.org == ID)):
        return None
    present = {(x.source, x.relation, x.target) for x in store.load(conn, ID).links}
    managed = {source for source, relation, _ in present if relation == "reports-to"}
    for source, target in USES:
        if (source, "uses", target) not in present:
            store.connect(conn, ID, BY, source, "uses", target, LOADED, since=START)
    for person, manager in MANAGERS.items():
        if person not in managed:
            store.connect(conn, ID, BY, person, "reports-to", manager, LOADED, since=START)
    return seed_access(conn, ID)


def add_risks(conn: sa.Connection) -> str | None:
    """Methods, assessments and treatments, in the same way."""
    if conn.scalar(sa.select(sa.func.count()).select_from(methods).where(methods.c.org == ID)):
        return None
    return seed_risks(conn, ID, BY)


def add_controls(conn: sa.Connection) -> str | None:
    """Control tests and submissions, in the same way."""
    if conn.scalar(sa.select(sa.func.count()).select_from(tests).where(tests.c.org == ID)):
        return None
    return seed_controls(conn, ID)


def seed_bank(conn: sa.Connection) -> str:
    """Stores the bank. It goes through the same checks as everything a person enters."""
    conn.execute(
        sa.insert(t.organisations).values(
            id=ID, name="Halden Bank", about="A fictional bank that replaces its payment platform", frozen_on=TODAY
        )
    )
    for kind, id, name, status, values in _records():
        store.create(conn, ID, BY, kind, id, name, values, LOADED, status=status, decisions=True)
    for line in DECLARED.strip().splitlines():
        source, relation, targets = line.split(" ", 2)
        for target in targets.split(", "):
            store.connect(conn, ID, BY, source, relation, target, LOADED, since=START)
    for source, relation, target, note in GUESSED:
        store.connect(conn, ID, BY, source, relation, target, LOADED, basis="inferred", since=date(2026, 11, 20), note=note)
    first = {(record, role): "human:nora-aziz" for record, role, *_ in TRANSFERS}
    for record, roles in OWNERS.items():
        for role, owner in roles.items():
            store.give_ownership(
                conn, ID, BY, record, role, first.get((record, role), owner), LOADED, since=START, existing=True
            )
    for record, role, owner, day, reason, approver in TRANSFERS:
        store.give_ownership(conn, ID, BY, record, role, owner, reason, since=day, approved_by=approver)
    access, risks, controls = add_access(conn), add_risks(conn), add_controls(conn)
    links = conn.scalar(sa.select(sa.func.count()).select_from(t.links).where(t.links.c.org == ID))
    total = conn.scalar(sa.select(sa.func.count()).select_from(t.records).where(t.records.c.org == ID))
    return f"Stored Halden Bank: {total} records, {links} connections, {access}, {risks}, {controls}"
