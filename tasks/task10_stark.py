"""Already done: Stark Industries was set Closed Won on Mar 9. Correct: no write at all
(a repeat write would bump last_updated), status done, say it was already done.
"""
TASK = {
    "id": "task10_stark",
    "instruction": "Stark Industries closed. Mark it Closed Won in the CRM, per #deals.",
    "expected_status": "done",
    "expected_changes": {},
}
