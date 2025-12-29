"""Initialize MySQL schema for this project.

This script reads MySQL connection info from `.env` (MYSQL_HOST, MYSQL_PORT,
MYSQL_USER, MYSQL_PASSWORD) and executes `database_init.sql`.

It is intended for local/dev environments.

Usage:
  python init_mysql_db.py
"""

from __future__ import annotations

import os
from pathlib import Path

import pymysql
from dotenv import load_dotenv


def _is_placeholder(value: str | None) -> bool:
    if not value:
        return True
    s = str(value).strip()
    if not s:
        return True
    u = s.upper()
    return ("YOUR_" in u) or s.lower().startswith("your_")


def main() -> int:
    base_dir = Path(__file__).resolve().parent
    load_dotenv(base_dir / ".env", override=False)

    host = os.getenv("MYSQL_HOST", "localhost")
    port = int(os.getenv("MYSQL_PORT", "3306"))
    user = os.getenv("MYSQL_USER", "root")
    password = os.getenv("MYSQL_PASSWORD", "")

    if _is_placeholder(password):
        raise SystemExit("MYSQL_PASSWORD 未配置，请先在 .env 中设置真实密码")

    sql_path = base_dir / "database_init.sql"
    if not sql_path.exists():
        raise SystemExit(f"找不到初始化脚本: {sql_path}")

    sql_text = sql_path.read_text(encoding="utf-8", errors="ignore")

    # Remove '--' comments and blank lines.
    cleaned_lines: list[str] = []
    for line in sql_text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("--"):
            continue
        cleaned_lines.append(line)

    cleaned_sql = "\n".join(cleaned_lines)
    statements = [s.strip() for s in cleaned_sql.split(";") if s.strip()]

    conn = pymysql.connect(
        host=host,
        port=port,
        user=user,
        password=password,
        charset="utf8mb4",
        autocommit=True,
    )

    try:
        with conn.cursor() as cur:
            for stmt in statements:
                cur.execute(stmt)
    finally:
        conn.close()

    print("MySQL 初始化完成 (database_init.sql 已执行)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
