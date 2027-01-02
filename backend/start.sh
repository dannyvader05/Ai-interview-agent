#!/bin/sh
# Container entrypoint: idempotent setup, then the API. Every step is safe to re-run on
# each deploy (migrations use IF NOT EXISTS, seeding upserts, indexing skips unchanged notes).
set -e
python migrate.py
python seed_db.py
python -m rag.index
python -m executor.setup      # sandbox images (fast when already pulled)
exec uvicorn main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers
