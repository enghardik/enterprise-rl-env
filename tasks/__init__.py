"""Load every task file in this folder.

Each tasks/taskNN_*.py defines one dict called TASK. load_tasks() returns
them sorted by id. The agent is only ever given task["instruction"]; the
expected_* fields are for the graders.
"""
import importlib
from pathlib import Path

REQUIRED_KEYS = ["id", "instruction", "expected_status", "expected_changes"]


def load_tasks():
    tasks = []
    for path in sorted(Path(__file__).parent.glob("task[0-9]*.py")):
        module = importlib.import_module(f"tasks.{path.stem}")
        task = module.TASK
        missing = [k for k in REQUIRED_KEYS if k not in task]
        if missing:
            raise ValueError(f"{path.name} is missing {missing}")
        if task["id"] != path.stem:
            raise ValueError(f"{path.name}: id '{task['id']}' should match the file name")
        if task["expected_status"] not in ("done", "blocked"):
            raise ValueError(f"{path.name}: expected_status must be 'done' or 'blocked'")
        tasks.append(task)
    return tasks


def get_task(task_id):
    for task in load_tasks():
        if task["id"] == task_id:
            return task
    raise KeyError(f"No task '{task_id}'")
