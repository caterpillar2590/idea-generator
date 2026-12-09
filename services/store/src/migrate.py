"""Tiny forward-only migration runner: applies migrations/*.sql in name order,
each in its own transaction, once. Safe to run twice and from two pods at once
(advisory lock). Usage: python -m src.migrate"""
import os
import sys
from pathlib import Path

from .db import make_pool

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"
LOCK_ID = 727001


def migrate(pool, directory: Path = MIGRATIONS_DIR) -> list:
    applied_now = []
    with pool.connection() as conn:
        conn.execute("SELECT pg_advisory_lock(%s)", (LOCK_ID,))
        try:
            conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations "
                         "(name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())")
            conn.commit()
            done = {r["name"] for r in conn.execute("SELECT name FROM schema_migrations")}
            for f in sorted(directory.glob("*.sql")):
                if f.name in done:
                    continue
                with conn.transaction():
                    conn.execute(f.read_text())
                    conn.execute("INSERT INTO schema_migrations(name) VALUES (%s)", (f.name,))
                applied_now.append(f.name)
        finally:
            conn.execute("SELECT pg_advisory_unlock(%s)", (LOCK_ID,))
            conn.commit()
    return applied_now


if __name__ == "__main__":
    url = os.environ.get("DATABASE_URL")
    if not url:
        sys.exit("DATABASE_URL is not set")
    pool = make_pool(url, max_size=2)
    print("applied:", migrate(pool) or "nothing to do")
    pool.close()
