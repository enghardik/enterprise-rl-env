"""Fixed values shared by the world, the tools and the graders."""
from pathlib import Path

# The world's "today". Tools stamp this instead of the real clock, so every
# run is deterministic and expected end states can be written down exactly.
TODAY = "2026-03-16"

STAGES = [
    "Prospecting",
    "Qualification",
    "Proposal",
    "Negotiation",
    "Closed Won",
    "Closed Lost",
]

# The Slack user the agent acts as when it posts messages.
AGENT_HANDLE = "salesbot"

WORLD_DIR = Path(__file__).parent
SCHEMA_PATH = WORLD_DIR / "schema.sql"
MASTER_DB = WORLD_DIR / "world.db"
