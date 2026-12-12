# implements: DB-TIME-OFF-STORE-012
"""Apply db/*.sql in filename order. Every file is idempotent.

The API calls ``apply()`` once per cold start, so a new database (production or
a preview branch) gets its schema on first use without anyone handling its
credentials locally. ``python db/migrate.py`` does the same against $DATABASE_URL.
"""
import os
import sys
from pathlib import Path

import psycopg

SQL_FILES = sorted(Path(__file__).parent.glob("*.sql"))


def apply(conn: psycopg.Connection) -> list[str]:
    for f in SQL_FILES:
        conn.execute(f.read_text(encoding="utf-8"))
    return [f.name for f in SQL_FILES]


def migrate(url: str) -> list[str]:
    with psycopg.connect(url) as conn:
        return apply(conn)


if __name__ == "__main__":
    url = os.environ.get("DATABASE_URL")
    if not url:
        sys.exit("DATABASE_URL is not set")
    print("applied:", ", ".join(migrate(url)))
