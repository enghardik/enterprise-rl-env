"""Per-run copies of the world, and a diff between two databases.

- make_run_copy(): copy the master world.db for one rollout. The agent's
  tools only ever touch this copy; the master is never modified.
- diff(): list exactly what changed between two databases. It does not
  know what *should* have changed; that's the grader's job.
"""
import json
import shutil
import sqlite3
from pathlib import Path

from world.constants import MASTER_DB


def make_run_copy(dest_path, master=MASTER_DB):
    """Copy the master database to dest_path and return the path."""
    dest_path = Path(dest_path)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(master, dest_path)
    return dest_path


def _table_names(conn):
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
    )
    return sorted(r[0] for r in rows)


def _rows_by_id(conn, table):
    """Return {id: {column: value}} for every row in the table."""
    cur = conn.execute(f"SELECT * FROM {table}")
    columns = [c[0] for c in cur.description]
    return {row[0]: dict(zip(columns, row)) for row in cur}


def diff(before_path, after_path):
    """Return the changes from before_path to after_path.

    Only tables with changes appear. An empty dict means nothing changed.

        {
          "deals": {
            "updated":  {2: {"stage": ["Negotiation", "Closed Won"], ...}},
            "inserted": [ {full row}, ... ],
            "deleted":  [ {full row}, ... ],
          },
          ...
        }
    """
    before = sqlite3.connect(before_path)
    after = sqlite3.connect(after_path)
    changes = {}

    for table in _table_names(before):
        old_rows = _rows_by_id(before, table)
        new_rows = _rows_by_id(after, table)

        inserted = [new_rows[i] for i in sorted(new_rows.keys() - old_rows.keys())]
        deleted = [old_rows[i] for i in sorted(old_rows.keys() - new_rows.keys())]

        updated = {}
        for row_id in sorted(old_rows.keys() & new_rows.keys()):
            old, new = old_rows[row_id], new_rows[row_id]
            changed = {col: [old[col], new[col]] for col in old if old[col] != new[col]}
            if changed:
                updated[row_id] = changed

        table_changes = {}
        if updated:
            table_changes["updated"] = updated
        if inserted:
            table_changes["inserted"] = inserted
        if deleted:
            table_changes["deleted"] = deleted
        if table_changes:
            changes[table] = table_changes

    before.close()
    after.close()
    return changes


if __name__ == "__main__":
    # Demo: copy the world, make two changes by hand, and diff.
    import tempfile

    from world.constants import TODAY

    run_db = make_run_copy(Path(tempfile.mkdtemp()) / "demo_run.db")
    conn = sqlite3.connect(run_db)
    conn.execute(
        "UPDATE deals SET stage = 'Closed Won', last_updated = ? WHERE name = 'Acme Corp'",
        (TODAY,),
    )
    conn.execute(
        "INSERT INTO messages (channel_id, author_id, ts, text) VALUES "
        "((SELECT id FROM channels WHERE name = 'deals'), "
        " (SELECT id FROM users WHERE handle = 'salesbot'), ?, 'Updated Acme Corp.')",
        (TODAY + "T09:00:00",),
    )
    conn.commit()
    conn.close()

    print("Diff master vs demo run (expect: 1 deal updated, 1 message inserted):")
    print(json.dumps(diff(MASTER_DB, run_db), indent=2, ensure_ascii=False))
    print("\nDiff master vs itself (expect: {}):", diff(MASTER_DB, MASTER_DB))
