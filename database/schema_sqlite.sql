-- AI Hiring Agent - SQLite schema (same tables/columns as schema.sql for MySQL).
-- Applied automatically by core/db.py the first time the app connects.
-- JSON columns are stored as TEXT; booleans as 0/1; dates as ISO-8601 text.

CREATE TABLE IF NOT EXISTS jobs (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    title         TEXT    NOT NULL,
    description   TEXT    NOT NULL,
    top_n         INTEGER NOT NULL DEFAULT 3,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS candidates (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id          INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    name            TEXT,
    email           TEXT,
    phone           TEXT,
    file_name       TEXT    NOT NULL,
    resume_text     TEXT,
    score           REAL,
    matched_skills  TEXT,
    missing_skills  TEXT,
    experience_years REAL,
    summary         TEXT,
    rank_position   INTEGER,
    status          TEXT    NOT NULL DEFAULT 'scored'
                    CHECK (status IN ('extraction_failed','score_failed','scored','shortlisted',
                                      'approved','rejected','interview_scheduled','selected',
                                      'not_selected','offered')),
    hr_note         TEXT,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_job_status ON candidates (job_id, status);

-- MySQL's "ON UPDATE CURRENT_TIMESTAMP" equivalent
CREATE TRIGGER IF NOT EXISTS trg_candidates_updated_at
AFTER UPDATE ON candidates FOR EACH ROW
BEGIN
    UPDATE candidates SET updated_at = CURRENT_TIMESTAMP WHERE id = OLD.id;
END;

CREATE TABLE IF NOT EXISTS interviews (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    candidate_id    INTEGER NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
    scheduled_at    DATETIME NOT NULL,          -- stored in local TIMEZONE from .env
    duration_min    INTEGER NOT NULL DEFAULT 45,
    mode            TEXT    NOT NULL DEFAULT 'Online',
    location        TEXT,
    interviewer     TEXT,
    questions       TEXT,
    invite_sent     INTEGER NOT NULL DEFAULT 0,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS offers (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    candidate_id    INTEGER NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
    position        TEXT    NOT NULL,
    annual_ctc      TEXT    NOT NULL,
    joining_date    DATE    NOT NULL,
    pdf_path        TEXT,
    sent_at         TIMESTAMP NULL,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
