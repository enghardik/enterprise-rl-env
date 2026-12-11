-- One database, two apps. `users` is shared by Slack and the CRM:
-- a deal's owner is the same person who posts in Slack.

CREATE TABLE users (
    id      INTEGER PRIMARY KEY,
    handle  TEXT NOT NULL UNIQUE,     -- Slack handle, used for @mentions
    name    TEXT NOT NULL,
    role    TEXT NOT NULL
);

-- Slack side ---------------------------------------------------------------

CREATE TABLE channels (
    id    INTEGER PRIMARY KEY,
    name  TEXT NOT NULL UNIQUE        -- without the leading '#'
);

CREATE TABLE messages (
    id          INTEGER PRIMARY KEY,
    channel_id  INTEGER NOT NULL REFERENCES channels(id),
    author_id   INTEGER NOT NULL REFERENCES users(id),
    ts          TEXT NOT NULL,        -- ISO 8601, e.g. 2026-03-14T10:05:00
    text        TEXT NOT NULL
);

-- CRM side -----------------------------------------------------------------

CREATE TABLE deals (
    id            INTEGER PRIMARY KEY,
    name          TEXT NOT NULL,
    stage         TEXT NOT NULL CHECK (stage IN (
                      'Prospecting', 'Qualification', 'Proposal',
                      'Negotiation', 'Closed Won', 'Closed Lost')),
    amount        INTEGER NOT NULL,   -- whole dollars
    owner_id      INTEGER NOT NULL REFERENCES users(id),
    last_updated  TEXT NOT NULL       -- ISO date, e.g. 2026-02-20
);
