"""Call every tool through run_tool() on a throwaway copy, with no AI model involved.

Run from the repo root:  python -m tools.smoke_test
"""
import json
import sqlite3
import tempfile
from pathlib import Path

from tools.registry import TOOL_DECLARATIONS, run_tool
from world.constants import MASTER_DB
from world.snapshot import diff, make_run_copy

CALLS = [
    # (tool name, args) -- exactly the shape the model would send
    ("list_channels", {}),
    ("list_users", {}),
    ("search_deals", {"query": "acme corp"}),          # lookalike: both Acme deals
    ("search_deals", {"stage": "Negotiation"}),
    ("search_deals", {"owner_id": 2}),                 # Raj's deals
    ("get_deal", {"deal_id": 2}),
    ("update_deal", {"deal_id": 2.0, "fields": {"stage": "Closed Won"}}),  # 2.0 accepted
    ("post_message", {"channel": "#deals", "text": "Moved Acme Corp to Closed Won."}),
    # Errors the agent should get back (and be able to recover from):
    ("search_deals", {"stage": "Won"}),
    ("get_deal", {"deal_id": 999}),
    ("update_deal", {"deal_id": 3, "fields": {"last_updated": "2026-03-16"}}),
    ("update_deal", {"deal_id": 3, "fields": {"stage": "Closed Won", "owner_id": 42}}),
    ("read_channel", {"channel": "sales"}),
    ("delete_deal", {"deal_id": 3}),
    ("get_deal", {"id": 3}),
]


def main():
    print(f"{len(TOOL_DECLARATIONS)} tool declarations: "
          + ", ".join(d["name"] for d in TOOL_DECLARATIONS) + "\n")

    run_db = make_run_copy(Path(tempfile.mkdtemp()) / "smoke.db")
    conn = sqlite3.connect(run_db)

    for name, args in CALLS:
        result = run_tool(conn, name, args)
        text = json.dumps(result, ensure_ascii=False)
        if len(text) > 160:
            text = text[:160] + " ..."
        print(f"{name}({json.dumps(args)})\n  -> {text}\n")

    # read_channel output is long; show just the count and the last message.
    deals = run_tool(conn, "read_channel", {"channel": "deals"})["messages"]
    print(f"read_channel(deals) -> {len(deals)} messages; last: {deals[-1]}\n")
    conn.close()

    print("Diff master vs smoke copy (expect: deal 2 updated, 1 message inserted, "
          "nothing from the error calls):")
    print(json.dumps(diff(MASTER_DB, run_db), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
