"""
Where LangGraph keeps each interview's state between requests (one thread_id per interview).

- "postgres" (default): langgraph-checkpoint-postgres, in the app's own database.
  Interviews survive server restarts and redeploys, and several server processes
  can share them.
- "memory": InMemorySaver. Lost on restart; handy for quick experiments.

Chosen with the CHECKPOINTER env var.
"""
import os

from langgraph.checkpoint.memory import InMemorySaver


def make_checkpointer(database_url: str | None, kind: str | None = None):
    kind = (kind or os.getenv("CHECKPOINTER", "postgres")).lower()
    if kind == "memory":
        return InMemorySaver()
    if kind != "postgres":
        raise ValueError(f"CHECKPOINTER must be 'postgres' or 'memory', not {kind!r}")

    # Imported here so the in-memory mode doesn't need psycopg 3 installed.
    from langgraph.checkpoint.postgres import PostgresSaver
    from psycopg.rows import dict_row
    from psycopg_pool import ConnectionPool

    # A pool, not one connection: FastAPI runs sync routes in a thread pool, so several
    # requests can read/write checkpoints at once. These connection settings are the
    # ones PostgresSaver requires (autocommit, dict rows, no server-side prepared statements).
    pool = ConnectionPool(
        _psycopg_url(database_url),
        min_size=1,
        max_size=10,
        kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
        open=True,
    )
    saver = PostgresSaver(pool)
    saver.setup()  # creates/migrates the checkpoint tables; safe to run every startup
    return saver


def _psycopg_url(url: str | None) -> str:
    """SQLAlchemy URLs may name a driver (postgresql+psycopg2://); psycopg wants plain postgresql://."""
    if not url:
        raise ValueError("DATABASE_URL is not set")
    scheme, rest = url.split("://", 1)
    return f"{scheme.split('+')[0]}://{rest}"
