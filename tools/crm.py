"""CRM-side tools. Same conventions as tools/slack.py.

- search_deals returns only ids and names ("which deals match?").
- get_deal returns one deal in full ("tell me everything about this one").
- update_deal can change name, stage, amount, owner_id, and always stamps
  last_updated = TODAY, even if the values didn't actually change.
"""
from world.constants import STAGES, TODAY

UPDATABLE_FIELDS = ["name", "stage", "amount", "owner_id"]


def _as_int(value):
    """Models sometimes send 2.0 instead of 2. Accept whole floats; else None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return None


def _bad_stage(stage):
    return {"error": f"Unknown stage '{stage}'. Valid stages: {', '.join(STAGES)}"}


def _user_exists(conn, user_id):
    return conn.execute("SELECT 1 FROM users WHERE id = ?", (user_id,)).fetchone() is not None


def search_deals(conn, query=None, stage=None, owner_id=None):
    sql = "SELECT id, name FROM deals WHERE 1=1"
    params = []

    if query:
        sql += " AND name LIKE ?"          # LIKE ignores case for ASCII in SQLite
        params.append(f"%{query}%")
    if stage:
        if stage not in STAGES:
            return _bad_stage(stage)
        sql += " AND stage = ?"
        params.append(stage)
    if owner_id is not None:
        owner_id = _as_int(owner_id)
        if owner_id is None:
            return {"error": "owner_id must be an integer user id."}
        sql += " AND owner_id = ?"
        params.append(owner_id)

    rows = conn.execute(sql + " ORDER BY id", params)
    return {"deals": [{"id": i, "name": n} for i, n in rows]}


def get_deal(conn, deal_id):
    deal_id = _as_int(deal_id)
    if deal_id is None:
        return {"error": "deal_id must be an integer."}

    row = conn.execute(
        "SELECT id, name, stage, amount, owner_id, last_updated FROM deals WHERE id = ?",
        (deal_id,),
    ).fetchone()
    if row is None:
        return {"error": f"No deal with id {deal_id}."}

    keys = ["id", "name", "stage", "amount", "owner_id", "last_updated"]
    return {"deal": dict(zip(keys, row))}


def update_deal(conn, deal_id, fields):
    deal_id = _as_int(deal_id)
    if deal_id is None:
        return {"error": "deal_id must be an integer."}
    if conn.execute("SELECT 1 FROM deals WHERE id = ?", (deal_id,)).fetchone() is None:
        return {"error": f"No deal with id {deal_id}."}
    if not isinstance(fields, dict) or not fields:
        return {"error": f"fields must be a non-empty object with any of: {', '.join(UPDATABLE_FIELDS)}"}

    # Validate every field before writing anything (all-or-nothing).
    clean = {}
    for key, value in fields.items():
        if key not in UPDATABLE_FIELDS:
            return {"error": f"Field '{key}' cannot be updated. Allowed: {', '.join(UPDATABLE_FIELDS)}"}
        if key == "name":
            if not isinstance(value, str) or not value.strip():
                return {"error": "name must be a non-empty string."}
            clean[key] = value.strip()
        elif key == "stage":
            if value not in STAGES:
                return _bad_stage(value)
            clean[key] = value
        elif key == "amount":
            amount = _as_int(value)
            if amount is None or amount < 0:
                return {"error": "amount must be a non-negative whole number of dollars."}
            clean[key] = amount
        elif key == "owner_id":
            owner_id = _as_int(value)
            if owner_id is None or not _user_exists(conn, owner_id):
                return {"error": f"owner_id {value} is not a valid user id."}
            clean[key] = owner_id

    clean["last_updated"] = TODAY
    assignments = ", ".join(f"{k} = ?" for k in clean)
    conn.execute(f"UPDATE deals SET {assignments} WHERE id = ?", [*clean.values(), deal_id])
    conn.commit()

    result = get_deal(conn, deal_id)
    return {"ok": True, "deal": result["deal"]}
