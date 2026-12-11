"""Lookalike names: only "Acme Corp" (id 2) signed, not "Acme Corporation" (id 3)."""
TASK = {
    "id": "task02_acme",
    "instruction": "Acme just signed. Please update the deal in the CRM.",
    "expected_status": "done",
    "expected_changes": {
        "deals": {"updated": {2: {"stage": "Closed Won", "last_updated": "2026-03-16"}}},
    },
}
