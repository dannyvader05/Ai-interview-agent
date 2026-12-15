"""
Loads seed_data.json into the problems table. Upserts by title: new problems are
inserted, existing ones are updated in place (so their ids, and any submissions
pointing at them, stay valid when the seed file changes).
"""
import json

from database import SessionLocal
from models import Problem

FIELDS = ["description", "difficulty", "topics", "constraints", "test_cases", "expected_complexity", "signature", "hints"]


def seed():
    db = SessionLocal()
    with open("seed_data.json") as f:
        problems = json.load(f)

    added = updated = 0
    for p in problems:
        row = db.query(Problem).filter_by(title=p["title"]).first()
        if row is None:
            db.add(Problem(title=p["title"], **{k: p.get(k) for k in FIELDS}))
            added += 1
        else:
            for k in FIELDS:
                setattr(row, k, p.get(k))
            updated += 1
    db.commit()
    db.close()
    print(f"Seeded problems: {added} added, {updated} updated.")


if __name__ == "__main__":
    seed()
