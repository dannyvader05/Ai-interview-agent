"""
Embeds knowledge_base.json into the knowledge_docs table.

    python -m rag.index          (from backend/, after python migrate.py)

Idempotent: a doc is re-embedded only when its text changed (content hash), and
docs removed from the JSON are deleted from the table.
"""
import hashlib
import json
from pathlib import Path

from database import SessionLocal
from models import KnowledgeDoc

from .embeddings import embed_documents

KB_PATH = Path(__file__).resolve().parent.parent / "knowledge_base.json"
KINDS = {"pattern", "concept", "pitfall"}


def doc_text(doc: dict) -> str:
    """What gets embedded: everything a query might match on, follow-ups included."""
    return "\n".join([
        doc["title"],
        f"Topics: {', '.join(doc['topics']) or 'general'}",
        doc["body"],
        "Follow-up questions: " + " ".join(doc["follow_ups"]),
    ])


def content_hash(doc: dict) -> str:
    return hashlib.sha256(doc_text(doc).encode()).hexdigest()


def load_docs(path: Path = KB_PATH) -> list[dict]:
    docs = json.loads(path.read_text())
    ids = [d["id"] for d in docs]
    if len(ids) != len(set(ids)):
        raise ValueError("knowledge_base.json has duplicate ids")
    for d in docs:
        if d["kind"] not in KINDS:
            raise ValueError(f"{d['id']}: kind must be one of {sorted(KINDS)}")
        if not d["follow_ups"]:
            raise ValueError(f"{d['id']}: needs at least one follow-up question")
    return docs


def index() -> None:
    docs = load_docs()
    db = SessionLocal()
    try:
        existing = {row.id: row for row in db.query(KnowledgeDoc)}
        stale = [d for d in docs if d["id"] not in existing or existing[d["id"]].content_hash != content_hash(d)]

        vectors = embed_documents([doc_text(d) for d in stale]) if stale else []
        for d, vector in zip(stale, vectors, strict=True):
            row = existing.get(d["id"]) or KnowledgeDoc(id=d["id"])
            row.title, row.kind, row.topics = d["title"], d["kind"], d["topics"]
            row.body, row.follow_ups = d["body"], d["follow_ups"]
            row.content_hash, row.embedding = content_hash(d), vector
            db.add(row)

        keep = {d["id"] for d in docs}
        removed = [row for row_id, row in existing.items() if row_id not in keep]
        for row in removed:
            db.delete(row)
        db.commit()
        print(f"Knowledge base: {len(docs)} docs, {len(stale)} embedded, {len(removed)} removed.")
    finally:
        db.close()


if __name__ == "__main__":
    index()
