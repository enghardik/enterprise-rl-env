"""Slack-side tools.

Every tool takes `conn` (this run's DB copy, supplied by our code) first,
then the arguments the model supplies. Every tool returns a dict: either
the result, or {"error": "..."} that the model can read and recover from.
"""
from world.constants import AGENT_HANDLE, TODAY


def _channel_id(conn, channel):
    """Look up a channel by name ('deals' or '#deals'). Returns None if unknown."""
    row = conn.execute(
        "SELECT id FROM channels WHERE name = ?", (channel.lstrip("#"),)
    ).fetchone()
    return row[0] if row else None


def _unknown_channel(conn, channel):
    names = [r[0] for r in conn.execute("SELECT name FROM channels ORDER BY name")]
    return {"error": f"Unknown channel '{channel}'. Channels: {', '.join(names)}"}


def list_channels(conn):
    names = [r[0] for r in conn.execute("SELECT name FROM channels ORDER BY id")]
    return {"channels": names}


def read_channel(conn, channel):
    channel_id = _channel_id(conn, channel)
    if channel_id is None:
        return _unknown_channel(conn, channel)

    rows = conn.execute(
        "SELECT m.id, u.handle, m.ts, m.text "
        "FROM messages m JOIN users u ON u.id = m.author_id "
        "WHERE m.channel_id = ? ORDER BY m.ts, m.id",
        (channel_id,),
    )
    messages = [{"id": i, "author": h, "ts": ts, "text": t} for i, h, ts, t in rows]
    return {"channel": channel.lstrip("#"), "messages": messages}


def post_message(conn, channel, text):
    channel_id = _channel_id(conn, channel)
    if channel_id is None:
        return _unknown_channel(conn, channel)
    if not text or not text.strip():
        return {"error": "Message text is empty."}

    cur = conn.execute(
        "INSERT INTO messages (channel_id, author_id, ts, text) "
        "VALUES (?, (SELECT id FROM users WHERE handle = ?), ?, ?)",
        (channel_id, AGENT_HANDLE, f"{TODAY}T09:00:00", text),
    )
    conn.commit()
    return {"ok": True, "message_id": cur.lastrowid}


def list_users(conn):
    rows = conn.execute("SELECT id, handle, name, role FROM users ORDER BY id")
    users = [{"id": i, "handle": h, "name": n, "role": r} for i, h, n, r in rows]
    return {"users": users}
