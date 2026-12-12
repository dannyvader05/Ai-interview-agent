"""
Run once to add the `topics` column to the interviews table.
Safe to run on an existing DB — IF NOT EXISTS prevents errors.

Usage:  python migrate.py
"""
from database import engine
from sqlalchemy import text

with engine.connect() as conn:
    conn.execute(text(
        "ALTER TABLE interviews ADD COLUMN IF NOT EXISTS topics VARCHAR[] DEFAULT '{}'"
    ))
    conn.commit()

print("Migration done: interviews.topics column added.")
