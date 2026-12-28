"""Static facts about Halden Freight, a fictional logistics company. No real organisation is described."""

FIRST = ["Mara", "Tomas", "Ines", "Ravi", "Lena", "Oskar", "Noor", "Felix", "Aiko", "Dario",
         "Selma", "Hugo", "Priya", "Emil", "Zara", "Jonas", "Leila", "Marek", "Yuna", "Pavel"]
LAST = ["Lindqvist", "Okoro", "Brandt", "Castellan", "Vesely", "Haugen", "Demir", "Moreau"]
DEPARTMENTS = ["finance", "operations", "engineering", "people", "marketing", "security"]

# application: (criticality, data it needs)
APPS: dict[str, tuple[int, list[str]]] = {
    "payments-core": (5, ["customer-ledger", "payment-cards"]),
    "settlement-engine": (5, ["settlement-ledger"]),
    "identity-broker": (5, ["identity-directory"]),
    "secrets-hub": (5, []),
    "web-store": (4, ["customer-profiles"]),
    "mobile-api": (4, ["customer-profiles"]),
    "shipping-hub": (4, ["shipment-records", "customer-profiles"]),
    "ci-forge": (4, []),
    "claims-portal": (3, ["customer-profiles"]),
    "hr-suite": (3, ["payroll", "employee-files"]),
    "crm": (3, ["customer-profiles"]),
    "analytics-lake": (3, ["analytics-warehouse"]),
    "procurement": (3, []),
    "ml-platform": (2, ["analytics-warehouse"]),
    "report-store": (2, ["report-archive"]),
    "ticketing": (2, []),
    "marketing-studio": (2, []),
    "notify-gateway": (2, []),
    "legacy-billing": (2, ["customer-ledger"]),
    "wiki": (1, []),
}

DATA = {
    "customer-ledger": "restricted", "payment-cards": "restricted", "payroll": "restricted",
    "identity-directory": "restricted", "settlement-ledger": "confidential",
    "customer-profiles": "confidential", "shipment-records": "confidential",
    "employee-files": "confidential", "analytics-warehouse": "internal", "report-archive": "internal",
}

# business service: (criticality, applications it needs)
SERVICES: dict[str, tuple[int, list[str]]] = {
    "customer-payments": (5, ["payments-core", "settlement-engine"]),
    "daily-settlement": (5, ["settlement-engine", "report-store"]),
    "online-store": (4, ["web-store", "mobile-api"]),
    "freight-delivery": (4, ["shipping-hub"]),
    "claims-handling": (3, ["claims-portal"]),
    "workforce": (3, ["hr-suite"]),
    "supplier-management": (3, ["procurement"]),
    "marketing": (2, ["marketing-studio", "crm"]),
}

VENDORS = {  # vendor: (integration account, application it connects to)
    "courierlink": ("courierlink-sync", "shipping-hub"),
    "mailbright": ("mailbright-send", "notify-gateway"),
    "supplynet": ("supplynet-feed", "procurement"),
    "adpulse": ("adpulse-import", "marketing-studio"),
    "surveyfox": ("surveyfox-pull", "crm"),
}

# parent agent -> [(sub-agent, applications it may read)]
AGENTS: dict[str, list[tuple[str, list[str]]]] = {
    "ops-orchestrator": [("reconcile-assistant", []), ("dispatch-planner", ["shipping-hub"])],
    "concierge": [("doc-summariser", ["wiki"]), ("ticket-triage", ["ticketing"])],
    "growth-lead": [("campaign-writer", ["marketing-studio"]), ("segment-finder", ["crm"])],
    "dev-companion": [("code-reviewer", ["ci-forge"]), ("test-writer", ["ci-forge"])],
    "insight-lead": [("query-runner", ["analytics-lake"]), ("chart-maker", ["report-store"])],
}
PARENT_APPS = {
    "ops-orchestrator": [("payments-core", "read"), ("payments-core", "admin"), ("settlement-engine", "read"),
                         ("report-store", "write"), ("shipping-hub", "read")],
    "concierge": [("wiki", "read"), ("ticketing", "read"), ("hr-suite", "write"), ("hr-suite", "read")],
    "growth-lead": [("marketing-studio", "read"), ("crm", "read")],
    "dev-companion": [("ci-forge", "read"), ("wiki", "read")],
    "insight-lead": [("analytics-lake", "read"), ("report-store", "read")],
}
