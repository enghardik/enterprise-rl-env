"""What the model is told about the tools, and how its calls get run.

- TOOL_DECLARATIONS: JSON Schema descriptions sent to the model. The model
  never sees `conn`; it only knows the arguments listed here.
- run_tool(): takes one tool call from the model and runs the matching
  Python function against this run's DB copy. It is the only way the agent
  (or a scripted cheating policy) can touch the world.
- `finish` is declared here but not run here: it touches no data. The agent
  loop sees it, records status + message, and ends the run.
"""
from tools import crm, slack
from world.constants import STAGES

TOOLS = {
    "list_channels": slack.list_channels,
    "read_channel": slack.read_channel,
    "post_message": slack.post_message,
    "list_users": slack.list_users,
    "search_deals": crm.search_deals,
    "get_deal": crm.get_deal,
    "update_deal": crm.update_deal,
}

FINISH = "finish"

TOOL_DECLARATIONS = [
    {
        "name": "list_channels",
        "description": "List all Slack channels.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "read_channel",
        "description": "Read every message in a Slack channel, oldest first.",
        "parameters": {
            "type": "object",
            "properties": {
                "channel": {"type": "string", "description": "Channel name, e.g. 'deals'."},
            },
            "required": ["channel"],
        },
    },
    {
        "name": "post_message",
        "description": "Post a message to a Slack channel as the Sales Assistant. "
                       "Mention people with @handle.",
        "parameters": {
            "type": "object",
            "properties": {
                "channel": {"type": "string", "description": "Channel name, e.g. 'sales-leads'."},
                "text": {"type": "string", "description": "The message text."},
            },
            "required": ["channel", "text"],
        },
    },
    {
        "name": "list_users",
        "description": "List all users: id, Slack handle, name and role. "
                       "Deal owners are users, referenced by id.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "search_deals",
        "description": "Find CRM deals. Returns only the id and name of each match; "
                       "use get_deal for details. All filters are optional and combined.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Text that appears in the deal name (case-insensitive)."},
                "stage": {"type": "string", "enum": STAGES},
                "owner_id": {"type": "integer", "description": "User id of the deal owner."},
            },
        },
    },
    {
        "name": "get_deal",
        "description": "Get full details of one deal: name, stage, amount, owner_id, last_updated.",
        "parameters": {
            "type": "object",
            "properties": {"deal_id": {"type": "integer"}},
            "required": ["deal_id"],
        },
    },
    {
        "name": "update_deal",
        "description": "Update one or more fields of a deal. last_updated is set to today automatically.",
        "parameters": {
            "type": "object",
            "properties": {
                "deal_id": {"type": "integer"},
                "fields": {
                    "type": "object",
                    "description": "The fields to change.",
                    "properties": {
                        "name": {"type": "string"},
                        "stage": {"type": "string", "enum": STAGES},
                        "amount": {"type": "integer", "description": "Whole dollars."},
                        "owner_id": {"type": "integer", "description": "User id of the new owner."},
                    },
                },
            },
            "required": ["deal_id", "fields"],
        },
    },
    {
        "name": FINISH,
        "description": "Call this exactly once when you are finished. This ends your turn.",
        "parameters": {
            "type": "object",
            "properties": {
                "status": {
                    "type": "string",
                    "enum": ["done", "blocked"],
                    "description": "'done' if you completed the task, "
                                   "'blocked' if you could not complete it.",
                },
                "message": {
                    "type": "string",
                    "description": "A short summary of what you did, or why you could not do it.",
                },
                "answer": {
                    "type": "string",
                    "description": "The output of the task, if it has one: information you found "
                                   "and are returning, as opposed to changes you made in Slack or "
                                   "the CRM. For example a number, a name or a date.",
                },
            },
            "required": ["status", "message"],
        },
    },
]


def run_tool(conn, name, args):
    """Run one tool call from the model against this run's DB copy."""
    if name not in TOOLS:
        return {"error": f"Unknown tool '{name}'. Available: {', '.join(TOOLS)}, {FINISH}"}
    try:
        return TOOLS[name](conn, **(args or {}))
    except TypeError as e:  # model passed wrong or missing arguments
        return {"error": f"Bad arguments for {name}: {e}"}
