"""
Database access layer. Plain SQL so you can see exactly what runs.
Every function opens a short-lived connection; fine for an HR tool's traffic.

DB_BACKEND in .env picks the engine:
- sqlite (default): a single file (SQLITE_PATH), no server or password needed.
  Tables are created automatically on first use.
- mysql: PyMySQL against DB_HOST/DB_USER/...; run scripts/init_db.py once first.

The SQL below is written once with %s placeholders; the SQLite cursor wrapper
translates them to SQLite's ? placeholders.
"""
import json
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime

from core import config


# ---------------- SQLite support ----------------
# Store dates/datetimes as ISO text and turn them back into Python objects on read,
# so pages can format them exactly as they do with MySQL.
sqlite3.register_adapter(datetime, lambda d: d.isoformat(" "))
sqlite3.register_adapter(date, lambda d: d.isoformat())
for _decl in ("DATETIME", "TIMESTAMP"):
    sqlite3.register_converter(_decl, lambda b: datetime.fromisoformat(b.decode()))
sqlite3.register_converter("DATE", lambda b: date.fromisoformat(b.decode()))

_SQLITE_SCHEMA = config.BASE_DIR / "database" / "schema_sqlite.sql"
_sqlite_ready = False


class _SqliteCursor:
    """Gives sqlite3 the same shape the code uses with PyMySQL's DictCursor:
    usable in `with`, %s placeholders, rows as dicts, .lastrowid."""

    def __init__(self, conn):
        self._cur = conn.cursor()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._cur.close()

    def execute(self, sql, params=()):
        self._cur.execute(sql.replace("%s", "?"), tuple(params or ()))

    def executemany(self, sql, seq):
        self._cur.executemany(sql.replace("%s", "?"), seq)

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()

    @property
    def lastrowid(self):
        return self._cur.lastrowid


class _SqliteConn:
    def __init__(self, conn):
        self._conn = conn

    def cursor(self):
        return _SqliteCursor(self._conn)

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()


def _dict_row(cursor, row):
    return {col[0]: row[i] for i, col in enumerate(cursor.description)}


def _sqlite_connect():
    global _sqlite_ready
    config.SQLITE_PATH.parent.mkdir(parents=True, exist_ok=True)
    raw = sqlite3.connect(config.SQLITE_PATH, detect_types=sqlite3.PARSE_DECLTYPES, timeout=30)
    raw.row_factory = _dict_row
    raw.execute("PRAGMA foreign_keys = ON")
    if not _sqlite_ready:
        raw.executescript(_SQLITE_SCHEMA.read_text(encoding="utf-8"))
        _sqlite_ready = True
    return _SqliteConn(raw)


def _mysql_connect():
    import pymysql
    from pymysql.cursors import DictCursor

    return pymysql.connect(
        host=config.DB_HOST,
        port=config.DB_PORT,
        user=config.DB_USER,
        password=config.DB_PASSWORD,
        database=config.DB_NAME,
        cursorclass=DictCursor,
        charset="utf8mb4",
        autocommit=False,
    )


@contextmanager
def get_conn():
    conn = _sqlite_connect() if config.DB_BACKEND == "sqlite" else _mysql_connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _decode_json_fields(row, fields=("matched_skills", "missing_skills", "questions")):
    if row is None:
        return None
    for f in fields:
        if f in row and isinstance(row[f], (str, bytes)):
            try:
                row[f] = json.loads(row[f])
            except (ValueError, TypeError):
                row[f] = []
    return row


# ---------------- jobs ----------------
def create_job(title: str, description: str, top_n: int) -> int:
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO jobs (title, description, top_n) VALUES (%s, %s, %s)",
            (title, description, top_n),
        )
        return cur.lastrowid


def list_jobs():
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """SELECT j.*, COUNT(c.id) AS candidate_count
               FROM jobs j LEFT JOIN candidates c ON c.job_id = j.id
               GROUP BY j.id ORDER BY j.created_at DESC, j.id DESC"""
        )
        return cur.fetchall()


def get_job(job_id: int):
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM jobs WHERE id = %s", (job_id,))
        return cur.fetchone()


def update_job_top_n(job_id: int, top_n: int):
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("UPDATE jobs SET top_n = %s WHERE id = %s", (top_n, job_id))


# ---------------- candidates ----------------
def insert_candidate(job_id: int, file_name: str, resume_text: str, result: dict | None,
                     status: str = "scored") -> int:
    result = result or {}
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """INSERT INTO candidates
               (job_id, name, email, phone, file_name, resume_text, score,
                matched_skills, missing_skills, experience_years, summary, status)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (
                job_id,
                result.get("name"),
                result.get("email"),
                result.get("phone"),
                file_name,
                resume_text,
                result.get("score"),
                json.dumps(result.get("matched_skills", [])),
                json.dumps(result.get("missing_skills", [])),
                result.get("experience_years"),
                result.get("summary"),
                status,
            ),
        )
        return cur.lastrowid


def update_score(candidate_id: int, result: dict):
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """UPDATE candidates SET name=%s, email=%s, phone=%s, score=%s, matched_skills=%s,
               missing_skills=%s, experience_years=%s, summary=%s, status='scored' WHERE id=%s""",
            (result.get("name"), result.get("email"), result.get("phone"), result.get("score"),
             json.dumps(result.get("matched_skills", [])),
             json.dumps(result.get("missing_skills", [])),
             result.get("experience_years"), result.get("summary"), candidate_id),
        )


def list_candidates(job_id: int, statuses: list[str] | None = None):
    sql = "SELECT * FROM candidates WHERE job_id = %s"
    params: list = [job_id]
    if statuses:
        sql += " AND status IN (" + ",".join(["%s"] * len(statuses)) + ")"
        params += statuses
    sql += " ORDER BY (rank_position IS NULL), rank_position, score DESC"
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(sql, params)
        return [_decode_json_fields(r) for r in cur.fetchall()]


def get_candidate(candidate_id: int):
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM candidates WHERE id = %s", (candidate_id,))
        return _decode_json_fields(cur.fetchone())


def update_candidate_status(candidate_id: int, status: str, hr_note: str | None = None):
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            "UPDATE candidates SET status = %s, hr_note = COALESCE(%s, hr_note) WHERE id = %s",
            (status, hr_note, candidate_id),
        )


def save_ranking(ranked: list[dict]):
    """ranked = [{'id':..,'rank_position':..,'status':..}, ...]"""
    with get_conn() as conn, conn.cursor() as cur:
        cur.executemany(
            "UPDATE candidates SET rank_position = %s, status = %s WHERE id = %s",
            [(r["rank_position"], r["status"], r["id"]) for r in ranked],
        )


# ---------------- interviews ----------------
def create_interview(candidate_id, scheduled_at, duration_min, mode, location, interviewer,
                     questions) -> int:
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """INSERT INTO interviews
               (candidate_id, scheduled_at, duration_min, mode, location, interviewer, questions)
               VALUES (%s,%s,%s,%s,%s,%s,%s)""",
            (candidate_id, scheduled_at, duration_min, mode, location, interviewer,
             json.dumps(questions or [])),
        )
        interview_id = cur.lastrowid  # read it BEFORE the next statement overwrites it
        cur.execute("UPDATE candidates SET status='interview_scheduled' WHERE id=%s",
                    (candidate_id,))
        return interview_id


def mark_invite_sent(interview_id: int):
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("UPDATE interviews SET invite_sent = TRUE WHERE id = %s", (interview_id,))


def update_interview_questions(interview_id: int, questions: list):
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("UPDATE interviews SET questions = %s WHERE id = %s",
                    (json.dumps(questions), interview_id))


def get_latest_interview(candidate_id: int):
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT * FROM interviews WHERE candidate_id=%s ORDER BY id DESC LIMIT 1",
            (candidate_id,),
        )
        return _decode_json_fields(cur.fetchone())


# ---------------- offers ----------------
def create_offer(candidate_id, position, annual_ctc, joining_date, pdf_path) -> int:
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """INSERT INTO offers (candidate_id, position, annual_ctc, joining_date, pdf_path)
               VALUES (%s,%s,%s,%s,%s)""",
            (candidate_id, position, annual_ctc, joining_date, str(pdf_path)),
        )
        return cur.lastrowid


def mark_offer_sent(offer_id: int, candidate_id: int):
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("UPDATE offers SET sent_at = %s WHERE id = %s", (datetime.now(), offer_id))
        cur.execute("UPDATE candidates SET status='offered' WHERE id=%s", (candidate_id,))


def get_offer(candidate_id: int):
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM offers WHERE candidate_id=%s ORDER BY id DESC LIMIT 1",
                    (candidate_id,))
        return cur.fetchone()


def pipeline_counts(job_id: int) -> dict:
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT status, COUNT(*) AS n FROM candidates WHERE job_id=%s GROUP BY status",
            (job_id,),
        )
        return {r["status"]: r["n"] for r in cur.fetchall()}
