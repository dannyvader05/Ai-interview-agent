import json
from database import SessionLocal
from models import Problem

def seed():
    db = SessionLocal()
    with open("seed_data.json") as f:
        problems = json.load(f)

    for p in problems:
        existing = db.query(Problem).filter_by(title=p["title"]).first()
        if existing:
            continue
        db.add(Problem(
            title=p["title"],
            description=p["description"],
            difficulty=p["difficulty"],
            topics=p["topics"],
            constraints=p["constraints"],
            test_cases=p["test_cases"],
            expected_complexity=p["expected_complexity"],
        ))
    db.commit()
    db.close()
    print(f"Seeded {len(problems)} problems.")

if __name__ == "__main__":
    seed()