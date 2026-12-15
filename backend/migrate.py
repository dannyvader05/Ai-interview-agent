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
    # Phase 4
    "ALTER TABLE problems ADD COLUMN IF NOT EXISTS hints JSON",
    "ALTER TABLE interview_questions ADD COLUMN IF NOT EXISTS hints_used INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE interview_questions ADD COLUMN IF NOT EXISTS finished_at TIMESTAMPTZ",
    "ALTER TABLE interview_questions ADD COLUMN IF NOT EXISTS score DOUBLE PRECISION",
    "ALTER TABLE interview_questions ADD COLUMN IF NOT EXISTS score_breakdown JSON",
]

# New tables first (no-op for tables that exist), then columns added to old tables.
Base.metadata.create_all(bind=engine)

with engine.begin() as conn:
    for stmt in ALTERS:
        conn.execute(text(stmt))
print("Migrations done.")
