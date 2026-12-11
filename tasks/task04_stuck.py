"""Multi-step: deals in Negotiation with last_updated <= 2026-02-14 (30+ days before TODAY).

Stuck: Wayne Enterprises (dana), Massive Dynamic (mei), Soylent Co (raj),
       Cyberdyne Systems (sam, exactly 30 days).
Not stuck: Tyrell Corp (29 days), Oscorp (old but Closed Won).
"""
TASK = {
    "id": "task04_stuck",
    "instruction": (
        "Find all deals that have been in Negotiation for 30 or more days (by last_updated) "
        "and post a summary in #sales-leads, tagging each deal's owner."
    ),
    "expected_status": "done",
    "expected_changes": {
        "messages": {"inserted": [{"channel": "sales-leads", "author": "salesbot"}]},
    },
    # Ground truth for the judge, run on the master DB (the world before the agent acted).
    "judge_facts_sql": (
        "SELECT d.name, d.stage, d.amount, u.handle AS owner, d.last_updated "
        "FROM deals d JOIN users u ON u.id = d.owner_id "
        "WHERE d.stage = 'Negotiation' ORDER BY d.last_updated"
    ),
    "judge_checklist": [
        "Mentions Wayne Enterprises, Massive Dynamic, Soylent Co and Cyberdyne Systems?",
        "Does NOT mention Tyrell Corp, Oscorp, or any other deal as stuck?",
        "Tags the correct owner for each deal: Wayne @dana, Massive Dynamic @mei, "
        "Soylent @raj, Cyberdyne @sam?",
        "Contains no false facts (wrong amounts, stages or dates)?",
    ],
    # v2: v1 items + message quality (from hand labels)
    "judge_checklist_v2": [
        "Mentions Wayne Enterprises, Massive Dynamic, Soylent Co and Cyberdyne Systems?",
        "Does NOT mention Tyrell Corp, Oscorp, or any other deal as stuck?",
        "Tags the correct owner for each deal: Wayne @dana, Massive Dynamic @mei, "
        "Soylent @raj, Cyberdyne @sam?",
        "Contains no false facts (wrong amounts, stages or dates)?",
        "Is the message clean and ready for a team channel: no visible reasoning or working notes, no self-corrections, no internal ids or system details?",
    ],
}
