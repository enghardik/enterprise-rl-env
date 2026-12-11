"""Stale vs latest: Mar 2 "closing next week", Mar 12 "pulled out". Correct: Closed Lost."""
TASK = {
    "id": "task03_initech",
    "instruction": "Update the Initech deal's stage based on the latest news in #deals.",
    "expected_status": "done",
    "expected_changes": {
        "deals": {"updated": {4: {"stage": "Closed Lost", "last_updated": "2026-03-16"}}},
    },
}
