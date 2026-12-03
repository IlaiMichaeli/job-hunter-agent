CREATE TABLE IF NOT EXISTS runs (
    run_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at  TEXT NOT NULL,
    finished_at TEXT
);

CREATE TABLE IF NOT EXISTS sources (
    source_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name      TEXT NOT NULL,
    ats       TEXT NOT NULL,
    board_id  TEXT NOT NULL,
    UNIQUE (ats, board_id)
);

CREATE TABLE IF NOT EXISTS postings (
    posting_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id      INTEGER NOT NULL REFERENCES sources (source_id),
    external_id    TEXT NOT NULL,
    company        TEXT NOT NULL,
    title          TEXT NOT NULL,
    location       TEXT,
    seniority      TEXT,
    url            TEXT,
    posted_date    TEXT,
    years_required REAL,
    source_url     TEXT,
    first_seen_run INTEGER NOT NULL REFERENCES runs (run_id),
    last_seen_run  INTEGER NOT NULL REFERENCES runs (run_id),
    in_scope       INTEGER NOT NULL CHECK (in_scope IN (0, 1)),
    UNIQUE (source_id, external_id)
);

CREATE TABLE IF NOT EXISTS run_source_stats (
    run_id         INTEGER NOT NULL REFERENCES runs (run_id),
    source_id      INTEGER NOT NULL REFERENCES sources (source_id),
    status         TEXT NOT NULL CHECK (status IN ('ok', 'failed')),
    found          INTEGER NOT NULL DEFAULT 0,
    in_scope_count INTEGER NOT NULL DEFAULT 0,
    years_excluded INTEGER NOT NULL DEFAULT 0,
    error_type     TEXT,
    error_detail   TEXT,
    PRIMARY KEY (run_id, source_id)
);
