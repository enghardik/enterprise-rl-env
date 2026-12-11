"""Combine the state grader and the AI judge into one verdict per run.

v1 combination rule (simple on purpose; a design question for later):
  - tasks without a checklist: final = state grader
  - tasks with a checklist:    final passes only if BOTH pass
                               (state = structure right, judge = content right)

Usage (from the repo root):
  python -m graders.combine runs/<batch>
"""
import json
import sys
from pathlib import Path

from google import genai

from graders.llm_judge import JUDGE_VERSION, judge_run
from graders.state_grader import GRADER_VERSION, find_event, grade_run, read_log
from tasks import get_task

COMBINED_VERSION = f"{GRADER_VERSION}+{JUDGE_VERSION}"


def grade_run_combined(task, run_db, log_path, client=None):
    state = grade_run(task, run_db, log_path)
    judge = judge_run(task, run_db, client)
    passed = state["passed"] and (judge is None or judge["passed"])
    return {
        "grader": COMBINED_VERSION,
        "task_id": task["id"],
        "run": state["run"],
        "passed": passed,
        "state": state,
        "judge": judge,
    }


def grade_batch_combined(batch_dir):
    client = genai.Client()
    results = []
    for log_path in sorted(Path(batch_dir).glob("*.jsonl")):
        task = get_task(find_event(read_log(log_path), "start")["task_id"])
        results.append(grade_run_combined(task, log_path.with_suffix(".db"), log_path, client))
    return results


def main():
    if len(sys.argv) != 2:
        print("Usage: python -m graders.combine runs/<batch>")
        sys.exit(1)
    batch_dir = Path(sys.argv[1])
    results = grade_batch_combined(batch_dir)

    for r in results:
        judge = r["judge"]
        judge_txt = "-" if judge is None else f"{judge['score']:.2f}"
        print(f"{'PASS' if r['passed'] else 'FAIL'}  {r['run']:<30} "
              f"state={'pass' if r['state']['passed'] else 'fail'}  judge={judge_txt}")
        for reason in r["state"]["reasons"]:
            print(f"        - state: {reason[:150]}")
        if judge:
            for item in judge["items"]:
                if item["answer"] == "no":
                    print(f"        - judge: NO  {item['question'][:60]}... ({item['reason'][:120]})")
            if judge.get("note"):
                print(f"        - judge: {judge['note']}")

    passed = sum(r["passed"] for r in results)
    print(f"\n{passed}/{len(results)} runs passed ({COMBINED_VERSION})")
    out = batch_dir / f"grades_{COMBINED_VERSION}.json"
    out.write_text(json.dumps(results, indent=2, ensure_ascii=False))
    print(f"Saved: {out}")


if __name__ == "__main__":
    main()
