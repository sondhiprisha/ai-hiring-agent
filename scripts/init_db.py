"""
Creates the database, the app user (optional) and all tables.

Usage:
    python scripts/init_db.py                 # uses DB_* from .env (DB must be creatable by that user)
    python scripts/init_db.py --root-password YOURROOTPW   # also creates DB_USER with DB_PASSWORD
"""
import argparse
import sys
from pathlib import Path

import pymysql

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import config  # noqa: E402

SCHEMA = Path(__file__).resolve().parent.parent / "database" / "schema.sql"


def run_sql_file(conn, path: Path, db_name: str):
    sql = path.read_text(encoding="utf-8").replace("ai_hiring", db_name)
    statements = [s.strip() for s in sql.split(";")]
    with conn.cursor() as cur:
        for stmt in statements:
            lines = [l for l in stmt.splitlines() if not l.strip().startswith("--")]
            stmt = "\n".join(lines).strip()
            if stmt:
                cur.execute(stmt)
    conn.commit()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root-user", default="root")
    ap.add_argument("--root-password", default=None,
                    help="If given, connect as root and create DB_USER/DB_PASSWORD too.")
    args = ap.parse_args()

    if args.root_password is not None:
        conn = pymysql.connect(host=config.DB_HOST, port=config.DB_PORT,
                               user=args.root_user, password=args.root_password)
        with conn.cursor() as cur:
            cur.execute(f"CREATE USER IF NOT EXISTS '{config.DB_USER}'@'%%' IDENTIFIED BY %s",
                        (config.DB_PASSWORD,))
            cur.execute(f"CREATE USER IF NOT EXISTS '{config.DB_USER}'@'localhost' IDENTIFIED BY %s",
                        (config.DB_PASSWORD,))
            for host in ("%", "localhost"):
                cur.execute(f"GRANT ALL PRIVILEGES ON `{config.DB_NAME}`.* TO "
                            f"'{config.DB_USER}'@'{host}'")
            cur.execute("FLUSH PRIVILEGES")
    else:
        conn = pymysql.connect(host=config.DB_HOST, port=config.DB_PORT,
                               user=config.DB_USER, password=config.DB_PASSWORD)

    run_sql_file(conn, SCHEMA, config.DB_NAME)
    conn.close()
    print(f"Database '{config.DB_NAME}' is ready on {config.DB_HOST}:{config.DB_PORT}")


if __name__ == "__main__":
    main()
