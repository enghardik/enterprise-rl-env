"""Compare hand labels with grader verdicts.

Reads eval/labels/labels.jsonl (the human labels) and the saved grade files
in the batch folder, then prints agreement and every disagreement:
  false pass = grader PASS, human FAIL  (grader too lenient / hackable)
  false fail = grader FAIL, human PASS  (grader too strict)

Usage (from the repo root):
  python -m eval.agreement runs/v1_flash_lite
"""
import json
import sys
from pathlib import Path

LABELS = Path("eval/labels/labels.jsonl")


def load_labels():
    with open(LABELS, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_verdicts(batch_dir):
    """{grader name: {run: passed}} for every grades_*.json in the batch."""
    verdicts = {}
    for path in sorted(Path(batch_dir).glob("grades_*.json")):
        name = path.stem.replace("grades_", "")
        verdicts[name] = {r["run"]: r["passed"] for r in json.loads(path.read_text())}
    return verdicts


def main():
    if len(sys.argv) != 2:
        print("Usage: python -m eval.agreement runs/<batch>")
        sys.exit(1)
    labels = load_labels()
    verdicts = load_verdicts(sys.argv[1])

    for grader, by_run in verdicts.items():
        agree, false_pass, false_fail = 0, [], []
        for lab in labels:
            human = lab["label"] == "pass"
            graded = by_run[lab["run"]]
            if graded == human:
                agree += 1
            elif graded:
                false_pass.append(lab)
            else:
                false_fail.append(lab)

        print(f"\n=== {grader}: agrees with human on {agree}/{len(labels)}")
        for lab in false_pass:
            print(f"  FALSE PASS  {lab['run']:<24} human: {lab['note']}")
        for lab in false_fail:
            print(f"  FALSE FAIL  {lab['run']:<24} human: {lab['note']}")


if __name__ == "__main__":
    main()
