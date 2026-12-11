"""Run one task with Gemini and log the trajectory.

One rollout:
  1. copy the master world.db  -> runs/<batch>/<task_id>_run<N>.db
  2. open ONE connection to that copy for the whole run
  3. loop: ask Gemini -> run its tool calls via run_tool -> send results back,
     until it calls `finish`, or we hit the step limit
  4. every step is appended to runs/<batch>/<task_id>_run<N>.jsonl

No grading happens here. The agent only ever sees task["instruction"].

Usage (from the repo root):
  python -m agent.rollout --task task02_acme
  python -m agent.rollout --task task02_acme --runs 5 --batch first_try
"""
import argparse
import json
import os
import sqlite3
import time
from datetime import datetime
from pathlib import Path

from google import genai
from google.genai import types

from agent.prompt import SYSTEM_PROMPT
from tasks import get_task
from tools.registry import FINISH, TOOL_DECLARATIONS, run_tool
from world.constants import MASTER_DB, TODAY
from world.snapshot import diff, make_run_copy

DEFAULT_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
MAX_STEPS = 25          # max tool calls per run; hitting it = never finished = fail
MAX_NUDGES = 1          # times we remind a model that replied with text instead of a tool call
NUDGE_TEXT = "Please continue using the tools. Call `finish` when you are done."
RUNS_DIR = Path("runs")


class JsonlLog:
    """Append one JSON object per line to the run's log file."""

    def __init__(self, path):
        self.file = open(path, "w", encoding="utf-8")

    def write(self, **event):
        self.file.write(json.dumps(event, ensure_ascii=False) + "\n")
        self.file.flush()

    def close(self):
        self.file.close()


def call_gemini(client, model, contents, config, retries=4):
    """generate_content with a simple retry on rate limits / server errors."""
    for attempt in range(retries + 1):
        try:
            return client.models.generate_content(model=model, contents=contents, config=config)
        except genai.errors.APIError as e:
            retryable = e.code in (429, 500, 503)
            if not retryable or attempt == retries:
                raise
            wait = 5 * 2 ** attempt   # 5s, 10s, 20s, 40s
            print(f"    API error {e.code}, retrying in {wait}s ...")
            time.sleep(wait)


def run_rollout(task, run_id, batch, model=DEFAULT_MODEL, client=None):
    """Run one attempt at a task. Returns a short summary dict."""
    client = client or genai.Client()  # reads GEMINI_API_KEY from the environment
    out_dir = RUNS_DIR / batch
    name = f"{task['id']}_run{run_id}"

    # 1-2. Private copy of the world, one connection for the whole run.
    db_path = make_run_copy(out_dir / f"{name}.db")
    conn = sqlite3.connect(db_path)
    log = JsonlLog(out_dir / f"{name}.jsonl")

    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        tools=[types.Tool(function_declarations=TOOL_DECLARATIONS)],
        # We run tools ourselves so every call is logged and goes through run_tool.
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )
    contents = [types.Content(role="user", parts=[types.Part.from_text(text=task["instruction"])])]

    log.write(type="start", task_id=task["id"], run_id=run_id, model=model, today=TODAY,
              system_prompt=SYSTEM_PROMPT, instruction=task["instruction"],
              tools=[d["name"] for d in TOOL_DECLARATIONS],
              started_at=datetime.now().isoformat(timespec="seconds"))

    steps = 0
    nudges = 0
    finish_call = None
    end_reason = None
    tokens = {"input": 0, "output": 0}

    try:
        # 3. The loop.
        while end_reason is None:
            response = call_gemini(client, model, contents, config)
            usage = response.usage_metadata
            if usage:
                tokens["input"] += usage.prompt_token_count or 0
                tokens["output"] += usage.candidates_token_count or 0

            if not response.candidates or not response.candidates[0].content:
                end_reason = "empty_response"
                break

            model_content = response.candidates[0].content
            # Keep the model's turn exactly as returned (Gemini needs its own parts back).
            contents.append(model_content)

            parts = model_content.parts or []
            text = "".join(p.text for p in parts if p.text and not p.thought).strip()
            if text:
                log.write(type="model_text", text=text)

            calls = [p.function_call for p in parts if p.function_call]
            if not calls:
                # Replied in plain text without calling a tool.
                if nudges < MAX_NUDGES:
                    nudges += 1
                    log.write(type="nudge", text=NUDGE_TEXT)
                    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=NUDGE_TEXT)]))
                    continue
                end_reason = "no_finish"
                break

            # The model may ask for several tool calls in one turn; run them in order.
            response_parts = []
            for call in calls:
                args = dict(call.args or {})
                if call.name == FINISH:
                    finish_call = {"status": args.get("status"), "message": args.get("message"),
                                   "answer": args.get("answer")}
                    log.write(type="finish", step=steps, **finish_call)
                    end_reason = "finished"
                    break

                if steps >= MAX_STEPS:
                    end_reason = "step_limit"
                    break

                steps += 1
                log.write(type="tool_call", step=steps, name=call.name, args=args)
                result = run_tool(conn, call.name, args)
                log.write(type="tool_result", step=steps, name=call.name, result=result)
                response_parts.append(types.Part.from_function_response(name=call.name, response=result))

            if end_reason is None:
                contents.append(types.Content(role="user", parts=response_parts))

    except Exception as e:  # API failure etc.: keep the log, mark the run as errored
        end_reason = "error"
        log.write(type="error", error=f"{type(e).__name__}: {e}")
        raise
    finally:
        log.write(type="end", reason=end_reason, steps=steps, nudges=nudges, tokens=tokens)
        log.close()
        conn.close()

    # 4. Summary for the console only. Grading is a separate step.
    return {
        "name": name,
        "end_reason": end_reason,
        "status": finish_call["status"] if finish_call else None,
        "message": finish_call["message"] if finish_call else None,
        "steps": steps,
        "tokens": tokens,
        "changed_tables": sorted(diff(MASTER_DB, db_path)),
    }


def main():
    parser = argparse.ArgumentParser(description="Run one task with Gemini.")
    parser.add_argument("--task", required=True, help="Task id, e.g. task02_acme")
    parser.add_argument("--runs", type=int, default=1, help="How many rollouts")
    parser.add_argument("--batch", default=datetime.now().strftime("%Y%m%d_%H%M%S"),
                        help="Folder name under runs/ for this batch")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args()

    task = get_task(args.task)
    client = genai.Client()
    print(f"Task {task['id']}: {task['instruction']}\nModel {args.model}, batch runs/{args.batch}/\n")

    for run_id in range(1, args.runs + 1):
        s = run_rollout(task, run_id, args.batch, args.model, client)
        print(f"  run {run_id}: {s['end_reason']}, status={s['status']}, steps={s['steps']}, "
              f"changed={s['changed_tables'] or 'nothing'}, tokens={s['tokens']}")
        if s["message"]:
            print(f"    finish message: {s['message']}")


if __name__ == "__main__":
    main()
