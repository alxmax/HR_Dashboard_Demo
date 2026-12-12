"""Apply db/*.sql in filename order to $DATABASE_URL. Every file is idempotent."""
import os
import sys
from pathlib import Path

import psycopg


def migrate(url: str) -> list[str]:
    files = sorted(Path(__file__).parent.glob("*.sql"))
    with psycopg.connect(url) as conn:
        for f in files:
            conn.execute(f.read_text(encoding="utf-8"))
    return [f.name for f in files]


if __name__ == "__main__":
    url = os.environ.get("DATABASE_URL")
    if not url:
        sys.exit("DATABASE_URL is not set")
    print("applied:", ", ".join(migrate(url)))
