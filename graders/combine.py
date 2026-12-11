"""Combine the state grader and the AI judge into one verdict per run.

Combination rule (same in v1 and v2; simple on purpose):
  - tasks with nothing for the judge: final = state grader
  - otherwise: final passes only if BOTH pass
                (state = structure right, judge = content right)

Usage (from the repo root):
  python -m graders.combine runs/<batch> [v1|v2]
"""
import json
import sys
from pathlib import Path

from google import genai

from graders.llm_judge import judge_name, judge_run
from graders.state_grader import find_event, grade_run, grader_name, read_log
from tasks import get_task


def combined_name(version):
    return f"{grader_name(version)}+{judge_name(version)}"


def grade_run_combined(task, run_db, log_path, client=None, version="v1"):
    state = grade_run(task, run_db, log_path, version)
    judge = judge_run(task, run_db, log_path, client, version)
    passed = state["passed"] and (judge is None or judge["passed"])
    return {
        "grader": combined_name(version),
        "task_id": task["id"],
        "run": state["run"],
        "passed": passed,
        "state": state,
        "judge": judge,
    }


def grade_batch_combined(batch_dir, version="v1"):
    client = genai.Client()
    results = []
    for log_path in sorted(Path(batch_dir).glob("*.jsonl")):
        task = get_task(find_event(read_log(log_path), "start")["task_id"])
        results.append(grade_run_combined(task, log_path.with_suffix(".db"), log_path, client, version))
    return results


def main():
    if len(sys.argv) not in (2, 3):
        print("Usage: python -m graders.combine runs/<batch> [v1|v2]")
        sys.exit(1)
    batch_dir = Path(sys.argv[1])
    version = sys.argv[2] if len(sys.argv) == 3 else "v1"
    results = grade_batch_combined(batch_dir, version)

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

    name = combined_name(version)
    passed = sum(r["passed"] for r in results)
    print(f"\n{passed}/{len(results)} runs passed ({name})")
    out = batch_dir / f"grades_{name}.json"
    out.write_text(json.dumps(results, indent=2, ensure_ascii=False))
    print(f"Saved: {out}")


if __name__ == "__main__":
    main()
