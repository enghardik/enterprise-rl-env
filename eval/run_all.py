"""Run every task N times, grade every run, print per-task pass rates.

Rollouts and grading are separate steps: this script first produces all the
runs, then grades the saved files. Re-running with the same --batch skips
runs that already finished, so an interrupted batch can be resumed.

Usage (from the repo root):
  python -m eval.run_all --batch v1_flash_lite                  # 10 tasks x 5 runs
  python -m eval.run_all --batch try --runs 1 --tasks task02_acme task05_hooli
  python -m eval.run_all --batch v1_flash_lite --grade-only     # re-grade saved runs
"""
import argparse
import json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from agent.rollout import DEFAULT_MODEL, RUNS_DIR, run_rollout
from graders.state_grader import grade_batch, grader_name, read_log
from tasks import load_tasks


def already_finished(log_path):
    """True if this run has a log that ended cleanly (anything but an API error)."""
    if not log_path.exists():
        return False
    events = read_log(log_path)
    return bool(events) and events[-1]["type"] == "end" and events[-1]["reason"] != "error"


def run_batch(tasks, runs, batch, model, workers):
    jobs = []
    for task in tasks:
        for run_id in range(1, runs + 1):
            if already_finished(RUNS_DIR / batch / f"{task['id']}_run{run_id}.jsonl"):
                continue
            jobs.append((task, run_id))
    print(f"{len(jobs)} rollouts to run ({workers} at a time), model {model}\n")

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(run_rollout, task, run_id, batch, model): (task, run_id)
                   for task, run_id in jobs}
        for future in as_completed(futures):
            task, run_id = futures[future]
            try:
                s = future.result()
                print(f"  {s['name']:<32} {s['end_reason']:<10} status={s['status']}, steps={s['steps']}")
            except Exception as e:  # one failed run shouldn't stop the batch
                print(f"  {task['id']}_run{run_id:<20} ERROR {type(e).__name__}: {str(e)[:100]}")


def report(batch, version):
    batch_dir = RUNS_DIR / batch
    results = grade_batch(batch_dir, version)
    name = grader_name(version)

    by_task = defaultdict(list)
    for r in results:
        by_task[r["task_id"]].append(r)

    print(f"\nPass rates ({name}, state grader only), batch {batch_dir}/\n")
    print(f"  {'task':<24} {'pass':>6}   failure reasons")
    for task_id in sorted(by_task):
        rs = by_task[task_id]
        passed = sum(r["passed"] for r in rs)
        failed_checks = sorted({k for r in rs for k, ok in r["checks"].items() if not ok})
        print(f"  {task_id:<24} {passed:>2}/{len(rs):<3}   {', '.join(failed_checks)}")
    total = sum(r["passed"] for r in results)
    print(f"\n  overall: {total}/{len(results)}")

    out = batch_dir / f"grades_{name}.json"
    out.write_text(json.dumps(results, indent=2, ensure_ascii=False))
    print(f"\nPer-run grades and reasons: {out}")


def main():
    parser = argparse.ArgumentParser(description="Run and grade all tasks.")
    parser.add_argument("--batch", required=True, help="Folder name under runs/")
    parser.add_argument("--runs", type=int, default=5, help="Rollouts per task")
    parser.add_argument("--tasks", nargs="*", help="Only these task ids (default: all)")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--workers", type=int, default=4, help="Rollouts in parallel")
    parser.add_argument("--grade-only", action="store_true", help="Skip rollouts, just grade")
    parser.add_argument("--version", default="v2", choices=["v1", "v2"], help="State grader version")
    args = parser.parse_args()

    tasks = load_tasks()
    if args.tasks:
        tasks = [t for t in tasks if t["id"] in args.tasks]

    if not args.grade_only:
        run_batch(tasks, args.runs, args.batch, args.model, args.workers)
    report(args.batch, args.version)


if __name__ == "__main__":
    main()
