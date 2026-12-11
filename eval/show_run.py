"""Print runs in a compact, readable form for hand-labelling.

Deliberately shows NO grader verdict, so the labeller isn't biased.

Usage (from the repo root):
  python -m eval.show_run runs/v1_flash_lite task05_hooli_run5 task06_umbrella_run1
"""
import json
import sqlite3
import sys
from pathlib import Path

from graders.state_grader import read_log
from world.constants import MASTER_DB
from world.snapshot import diff


def short(text, n=90):
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[: n - 3] + "..."


def summarize_result(name, result):
    """One-line summary of a tool result."""
    if "error" in result:
        return f"ERROR {short(result['error'], 70)}"
    if name == "search_deals":
        return ", ".join(f"{d['name']} ({d['id']})" for d in result["deals"]) or "no matches"
    if name == "read_channel":
        return f"{len(result['messages'])} messages"
    if name == "get_deal":
        d = result["deal"]
        return f"{d['name']}: {d['stage']}, ${d['amount']:,}, owner {d['owner_id']}, updated {d['last_updated']}"
    if name == "list_users":
        return f"{len(result['users'])} users"
    if name == "list_channels":
        return ", ".join(result["channels"])
    if name in ("update_deal", "post_message"):
        return "ok"
    return short(json.dumps(result), 70)


def describe_changes(run_db):
    """Human-readable DB changes, with deal names and old -> new values."""
    changes = diff(MASTER_DB, run_db)
    if not changes:
        return ["(nothing changed)"]
    conn = sqlite3.connect(run_db)
    deal_name = dict(conn.execute("SELECT id, name FROM deals"))
    channel_name = dict(conn.execute("SELECT id, name FROM channels"))
    conn.close()

    lines = []
    for deal_id, cols in changes.get("deals", {}).get("updated", {}).items():
        parts = [f"{col} {old} -> {new}" for col, (old, new) in cols.items()]
        lines.append(f"deal {deal_name[deal_id]} ({deal_id}): " + "; ".join(parts))
    for m in changes.get("messages", {}).get("inserted", []):
        lines.append(f"message posted in #{channel_name[m['channel_id']]}")
    for table, kinds in changes.items():
        for kind in kinds:
            if (table, kind) not in (("deals", "updated"), ("messages", "inserted")):
                lines.append(f"{table}: {kind} {kinds[kind]}")
    return lines


def show(batch_dir, run_name):
    log_path = Path(batch_dir) / f"{run_name}.jsonl"
    events = read_log(log_path)
    start = events[0]
    print(f"### {run_name}")
    print(f'TASK: "{start["instruction"]}"\n')

    calls = {}
    for e in events:
        if e["type"] == "tool_call":
            calls[e["step"]] = e
        elif e["type"] == "tool_result":
            call = calls[e["step"]]
            args = ", ".join(f"{k}={json.dumps(v, ensure_ascii=False)}" for k, v in call["args"].items()
                             if not (call["name"] == "post_message" and k == "text"))
            print(f" {e['step']:>2}. {call['name']}({short(args, 60)})  ->  {summarize_result(e['name'], e['result'])}")
            if call["name"] == "post_message":
                for line in call["args"].get("text", "").splitlines():
                    print(f"        | {line}")
        elif e["type"] == "nudge":
            print("     (nudged: model replied with text only)")
        elif e["type"] == "finish":
            print(f"\nFINISH  {e['status']}: \"{e['message']}\"")
        elif e["type"] == "end" and e["reason"] != "finished":
            print(f"\nENDED WITHOUT FINISH: {e['reason']}")

    print("\nDB CHANGES:")
    for line in describe_changes(log_path.with_suffix(".db")):
        print(f"  - {line}")
    print()


def main():
    if len(sys.argv) < 3:
        print("Usage: python -m eval.show_run runs/<batch> <run_name> [<run_name> ...]")
        sys.exit(1)
    for run_name in sys.argv[2:]:
        show(sys.argv[1], run_name)


if __name__ == "__main__":
    main()
