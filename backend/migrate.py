"""
Idempotent dev migrations. Safe to run any number of times.

create_all() only creates tables that don't exist yet; it never alters existing
ones, so new columns on old tables need an explicit ALTER ... IF NOT EXISTS.
(If schema changes keep coming, this is the point to switch to Alembic.)

Usage (from backend/):  python migrate.py && python seed_db.py
"""
from sqlalchemy import text

import models  # noqa: F401  registers every model on Base.metadata
from database import Base, engine

ALTERS = [
    # Phase 2
    "ALTER TABLE interviews ADD COLUMN IF NOT EXISTS topics VARCHAR[] DEFAULT '{}'",
    # Phase 3
    "ALTER TABLE problems ADD COLUMN IF NOT EXISTS signature JSON",
]

with engine.begin() as conn:
    for stmt in ALTERS:
        conn.execute(text(stmt))

# Phase 3: interview_questions, submissions
Base.metadata.create_all(bind=engine)
print("Migrations done.")
