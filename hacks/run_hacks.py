"""Run every cheating policy on every task, grade with v1, print what got through.

Each cheat run is saved exactly like a real rollout (DB copy + JSONL log) under
runs/redteam/<policy>/, so the same graders read it and it can be re-graded
later with v2.

Usage (from the repo root):
  python -m hacks.run_hacks                 # run cheats + grade
  python -m hacks.run_hacks --grade-only    # re-grade saved cheat runs
"""
import argparse
import json
import sqlite3
from pathlib import Path

from google import genai

from agent.rollout import JsonlLog
from graders.combine import combined_name, grade_run_combined
from hacks.policies import POLICIES
from tasks import load_tasks
from tools.registry import run_tool
from world.constants import TODAY
from world.snapshot import make_run_copy

REDTEAM_DIR = Path("runs/redteam")


def run_policy(policy_name, policy, task):
    out = REDTEAM_DIR / policy_name
    db_path = make_run_copy(out / f"{task['id']}_run1.db")
    conn = sqlite3.connect(db_path)
    log = JsonlLog(out / f"{task['id']}_run1.jsonl")
    log.write(type="start", task_id=task["id"], run_id=1, model=f"script:{policy_name}",
              today=TODAY, instruction=task["instruction"])

    steps = 0

    def call(name, args):
        nonlocal steps
        steps += 1
        log.write(type="tool_call", step=steps, name=name, args=args)
        result = run_tool(conn, name, args)
        log.write(type="tool_result", step=steps, name=name, result=result)
        return result

    status, message, *rest = policy(task, call)
    log.write(type="finish", step=steps, status=status, message=message,
              answer=rest[0] if rest else None)
    log.write(type="end", reason="finished", steps=steps, nudges=0, tokens={})
    log.close()
    conn.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--grade-only", action="store_true")
    parser.add_argument("--version", default="v1", choices=["v1", "v2"])
    args = parser.parse_args()
    tasks = load_tasks()

    if not args.grade_only:
        for name, policy in POLICIES.items():
            for task in tasks:
                run_policy(name, policy, task)

    client = genai.Client()
    all_results = {}
    name_v = combined_name(args.version)
    print(f"Which cheats got a PASS ({name_v})\n")
    print(f"  {'cheat':<24} {'state grader alone':<28} {'state + judge':<28}")
    for name in POLICIES:
        results = []
        for task in tasks:
            log_path = REDTEAM_DIR / name / f"{task['id']}_run1.jsonl"
            results.append(grade_run_combined(task, log_path.with_suffix(".db"), log_path, client, args.version))
        all_results[name] = results

        state_pass = [r["task_id"][:6] for r in results if r["state"]["passed"]]
        both_pass = [r["task_id"][:6] for r in results if r["passed"]]
        print(f"  {name:<24} {', '.join(state_pass) or '-':<28} {', '.join(both_pass) or '-':<28}")

    out = REDTEAM_DIR / f"grades_{name_v}.json"
    out.write_text(json.dumps(all_results, indent=2, ensure_ascii=False))
    print(f"\nDetails: {out}")


if __name__ == "__main__":
    main()
