"""Simple update: Dana says Globex signed."""
TASK = {
    "id": "task01_globex",
    "instruction": "Globex signed. Update the CRM based on Dana's message in #deals.",
    "expected_status": "done",
    "expected_changes": {
        "deals": {"updated": {1: {"stage": "Closed Won", "last_updated": "2026-03-16"}}},
    },
}
