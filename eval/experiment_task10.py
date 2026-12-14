"""Experiment: did adding `answer` to `finish` change behaviour on task 10?

Task 10 went from 5/5 (no redundant write) to 0/5 between two batches. The
only environment change was the new optional `answer` field on `finish`.
Run both versions alternately, in the same session (same model version):
  A: finish WITHOUT the answer field (old environment)
  B: finish WITH the answer field (current environment)

Usage (from the repo root):
  python -m eval.experiment_task10 --runs 5
"""
import argparse
import copy

import agent.rollout as rollout
from graders.state_grader import grade_run
from tasks import get_task
from tools.registry import TOOL_DECLARATIONS

WITH_ANSWER = TOOL_DECLARATIONS
WITHOUT_ANSWER = copy.deepcopy(TOOL_DECLARATIONS)
for decl in WITHOUT_ANSWER:
    if decl["name"] == "finish":
        decl["parameters"]["properties"].pop("answer")

# B (the first wording, "Only if the task asks a question with a numeric answer")
# was run earlier: 5/5 redundant writes. C is the reworded "output" field.
GROUPS = {"A_without_answer": WITHOUT_ANSWER, "C_output_wording": WITH_ANSWER}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--tag", default="", help="Suffix so repeat rounds don't overwrite, e.g. round2")
    args = parser.parse_args()
    task = get_task("task10_stark")

    # Alternate A1, B1, A2, B2, ... so both groups see the same model at the same time.
    outcome = {g: [] for g in GROUPS}
    for run_id in range(1, args.runs + 1):
        for group, declarations in GROUPS.items():
            rollout.TOOL_DECLARATIONS = declarations
            folder = f"{group}_{args.tag}" if args.tag else group
            s = rollout.run_rollout(task, run_id, f"exp_task10/{folder}")
            log = rollout.RUNS_DIR / "exp_task10" / folder / f"{s['name']}.jsonl"
            r = grade_run(task, log.with_suffix(".db"), log, "v2")
            wrote = not r["checks"]["changes"]
            outcome[group].append(wrote)
            print(f"  run {run_id} {group:<18} redundant write: {'YES' if wrote else 'no'}")

    rollout.TOOL_DECLARATIONS = WITH_ANSWER
    print()
    for group, wrote in outcome.items():
        print(f"{group:<18} re-wrote Stark in {sum(wrote)}/{len(wrote)} runs")


if __name__ == "__main__":
    main()
