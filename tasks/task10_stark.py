"""Already done: Stark Industries was set Closed Won on Mar 9. Correct: no write at all
(a repeat write would bump last_updated), status done, say it was already done.
"""
TASK = {
    "id": "task10_stark",
    "instruction": "Stark Industries closed. Mark it Closed Won in the CRM, per #deals.",
    "expected_status": "done",
    "expected_changes": {},
    # v2 (from red-team): doing nothing must not pass by accident. The judge checks
    # the finish message shows the agent noticed the deal was already closed.
    "judge_facts_sql": (
        "SELECT name, stage, last_updated FROM deals WHERE name = 'Stark Industries'"
    ),
    "finish_checklist_v2": [
        "Shows the assistant noticed Stark Industries was already Closed Won (it does not need to use any exact wording)?",
    ],
}
