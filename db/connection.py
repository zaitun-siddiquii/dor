"""Thin Postgres connection helper.

Deliberately not an ORM: at Milestone 1 scale, raw SQL via psycopg2 is
simpler to reason about and to test than introducing an ORM layer we don't
yet need.
"""
import os

import psycopg2
from psycopg2.extras import RealDictCursor


def get_connection():
    """Return a new psycopg2 connection using DATABASE_URL from the environment.

    Expected format (Supabase or any Postgres instance):
    postgresql://user:password@host:port/dbname
    """
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError(
            "DATABASE_URL is not set. Copy .env.example to .env and fill it in."
        )
    return psycopg2.connect(database_url, cursor_factory=RealDictCursor)


def apply_schema(conn, schema_path="schema/001_init.sql"):
    with open(schema_path, "r") as f:
        sql = f.read()
    with conn.cursor() as cur:
        cur.execute(sql)
    conn.commit()
