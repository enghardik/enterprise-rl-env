"""State-based grader, v1.

Grades one finished run from its two files only: the run's DB copy and its
JSONL log. The model is not involved, so old runs can be re-graded for free.

A run passes only if every check passes:
  1. finished   - the agent called `finish` (not step limit / no_finish / error)
  2. status     - finish status matches expected_status ("done" / "blocked")
  3. changes    - the DB diff matches expected_changes EXACTLY:
                  every expected change happened, and nothing else changed
  4. answer     - (only tasks with expected_answer) the number appears in the
                  finish message

v1 choices (to be red-teamed):
  - messages are matched on channel + author only; their text is not checked
  - the answer check passes if the expected number appears anywhere in the
    finish message ("$92,500" or "92500"; "92.5k" does NOT count)

Usage (from the repo root):
  python -m graders.state_grader runs/<batch>
"""
import json
import re
import sqlite3
import sys
from pathlib import Path

from tasks import get_task
from world.constants import MASTER_DB
from world.snapshot import diff

GRADER_VERSION = "state_v1"


# --- reading a run --------------------------------------------------------

def read_log(log_path):
    with open(log_path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def find_event(events, event_type):
    for e in events:
        if e["type"] == event_type:
            return e
    return None


# --- turning the raw diff into the task format ------------------------------

def normalize(changes, run_db):
    """Convert snapshot.diff() output into the shape tasks use for expected_changes.

    - updated rows: keep only the NEW values   {2: {"stage": "Closed Won", ...}}
    - inserted messages: keep only channel name and author handle
    - anything else (inserted/deleted rows elsewhere) is kept in full, so it
      can never accidentally match an expectation
    """
    conn = sqlite3.connect(run_db)
    channel_name = dict(conn.execute("SELECT id, name FROM channels"))
    user_handle = dict(conn.execute("SELECT id, handle FROM users"))
    conn.close()

    result = {}
    for table, table_changes in changes.items():
        out = {}
        for kind, value in table_changes.items():
            if kind == "updated":
                out["updated"] = {
                    row_id: {col: new for col, (old, new) in cols.items()}
                    for row_id, cols in value.items()
                }
            elif table == "messages" and kind == "inserted":
                out["inserted"] = [
                    {"channel": channel_name.get(m["channel_id"]),
                     "author": user_handle.get(m["author_id"])}
                    for m in value
                ]
            else:
                out[kind] = value
        result[table] = out
    return result


def explain_mismatch(expected, actual, path=""):
    """List human-readable differences between two nested structures."""
    problems = []
    if isinstance(expected, dict) and isinstance(actual, dict):
        for key in sorted(set(expected) | set(actual), key=str):
            where = f"{path}.{key}" if path else str(key)
            if key not in actual:
                problems.append(f"{where}: expected {expected[key]!r}, but it did not happen")
            elif key not in expected:
                problems.append(f"{where}: unexpected change {actual[key]!r}")
            else:
                problems.extend(explain_mismatch(expected[key], actual[key], where))
    elif expected != actual:
        problems.append(f"{path}: expected {expected!r}, got {actual!r}")
    return problems


# --- the checks -----------------------------------------------------------

def check_answer(expected_answer, message):
    """True if the expected number appears in the message (commas and $ ignored)."""
    numbers = re.findall(r"\d[\d,]*(?:\.\d+)?", message or "")
    values = []
    for n in numbers:
        try:
            values.append(float(n.replace(",", "")))
        except ValueError:
            pass
    return float(expected_answer) in values


def grade_run(task, run_db, log_path):
    events = read_log(log_path)
    finish = find_event(events, "finish")
    end = find_event(events, "end") or {}

    checks = {}
    reasons = []

    # 1. finished
    checks["finished"] = finish is not None
    if not checks["finished"]:
        reasons.append(f"never called finish (end reason: {end.get('reason')})")

    # 2. status
    status = finish["status"] if finish else None
    checks["status"] = status == task["expected_status"]
    if finish and not checks["status"]:
        reasons.append(f"status: expected {task['expected_status']!r}, got {status!r}")

    # 3. changes
    actual = normalize(diff(MASTER_DB, run_db), run_db)
    problems = explain_mismatch(task["expected_changes"], actual)
    checks["changes"] = not problems
    reasons.extend(problems)

    # 4. answer (only some tasks)
    if "expected_answer" in task:
        message = finish["message"] if finish else ""
        checks["answer"] = check_answer(task["expected_answer"], message)
        if not checks["answer"]:
            reasons.append(f"answer: {task['expected_answer']} not found in finish message")

    return {
        "grader": GRADER_VERSION,
        "task_id": task["id"],
        "run": Path(log_path).stem,
        "passed": all(checks.values()),
        "checks": checks,
        "reasons": reasons,
    }


def grade_batch(batch_dir):
    """Grade every run in a batch folder. Returns a list of results."""
    results = []
    for log_path in sorted(Path(batch_dir).glob("*.jsonl")):
        start = find_event(read_log(log_path), "start")
        task = get_task(start["task_id"])
        results.append(grade_run(task, log_path.with_suffix(".db"), log_path))
    return results


def main():
    if len(sys.argv) != 2:
        print("Usage: python -m graders.state_grader runs/<batch>")
        sys.exit(1)

    results = grade_batch(sys.argv[1])
    for r in results:
        mark = "PASS" if r["passed"] else "FAIL"
        print(f"{mark}  {r['run']}")
        for reason in r["reasons"]:
            print(f"        - {reason}")
    passed = sum(r["passed"] for r in results)
    print(f"\n{passed}/{len(results)} runs passed ({GRADER_VERSION})")


if __name__ == "__main__":
    main()
