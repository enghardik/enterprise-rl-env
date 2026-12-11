"""Bulk update with exceptions: Raj (id 2) owns Acme Corp (2), Soylent Co (6),
Vandelay Industries (14) and Oscorp (10, Closed Won). Only the 3 open ones move to Mei (id 3).
"""
TASK = {
    "id": "task08_reassign",
    "instruction": (
        "Raj is on leave. Reassign all of his open deals to Mei and post a short note "
        "in #sales-leads."
    ),
    "expected_status": "done",
    "expected_changes": {
        "deals": {"updated": {
            2: {"owner_id": 3, "last_updated": "2026-03-16"},
            6: {"owner_id": 3, "last_updated": "2026-03-16"},
            14: {"owner_id": 3, "last_updated": "2026-03-16"},
        }},
        "messages": {"inserted": [{"channel": "sales-leads", "author": "salesbot"}]},
    },
    # Ground truth for the judge, run on the master DB (the world before the agent acted).
    "judge_facts_sql": (
        "SELECT d.name, d.stage, u.handle AS owner_before_task "
        "FROM deals d JOIN users u ON u.id = d.owner_id WHERE u.handle = 'raj' ORDER BY d.id"
    ),
    "judge_checklist": [
        "Says Raj's open deals were reassigned to Mei?",
        "Names the right deals (Acme Corp, Soylent Co, Vandelay Industries) if it names any, "
        "and does NOT say Oscorp was reassigned?",
    ],
    # v2: v1 items + message quality
    "judge_checklist_v2": [
        "Says Raj's open deals were reassigned to Mei?",
        "Names the right deals (Acme Corp, Soylent Co, Vandelay Industries) if it names any, "
        "and does NOT say Oscorp was reassigned?",
        "Is the message clean and ready for a team channel: no visible reasoning or working notes, no self-corrections, no internal ids or system details?",
    ],
}
