"""
Retriever tool: finds the knowledge notes most relevant to what's happening in
the interview. A plain function (db, query, topics) → docs, so Phase 7 can wrap
it as an MCP tool.

Ranking = cosine distance between query and doc embeddings (pgvector `<=>`),
minus a small boost for docs that share a topic with the problem. If the
embedding call fails (Gemini down), it falls back to topic overlap only, so the
interview never blocks on retrieval.
"""
import logging
from collections.abc import Callable

from sqlalchemy import case, literal
from sqlalchemy.orm import Session

from models import KnowledgeDoc

from .embeddings import embed_query

log = logging.getLogger(__name__)

TOPIC_BOOST = 0.05  # cosine distances of relevant docs sit around 0.25-0.45; this breaks near-ties
DEFAULT_K = 3


def retrieval_phase(stage: str) -> str | None:
    """Which kind of material a stage needs: probing questions, or follow-ups. None = no retrieval."""
    if stage in ("discussion", "coding"):
        return "discussion"
    if stage in ("follow_up", "wrap_up"):
        return "follow_up"
    return None


def build_query(problem: dict, phase: str, last_submission: dict | None, memory: dict | None) -> str:
    """
    The retrieval query is built from interview state, not from the last chat message:
    the problem, what the candidate's code did, and their long-term weak spots.
    This is what makes retrieval (and so the follow-up) differ per candidate.
    """
    parts = [f"Problem: {problem['title']}. {problem['description']}"]
    if phase == "discussion":
        parts.append("Looking for: edge cases, pitfalls and complexity questions to probe the candidate's approach.")
    else:
        parts.append("Looking for: follow-up questions, variations and optimisations after a working solution.")
    if last_submission:
        parts.append(f"Latest result: {last_submission['status']} in {last_submission['language']}.")
    if memory:
        if memory.get("weak_topics"):
            parts.append(f"Candidate is weak at: {', '.join(memory['weak_topics'])}.")
        if memory.get("mistakes"):
            parts.append(f"Candidate's typical mistakes: {'; '.join(m['label'] for m in memory['mistakes'])}.")
    return "\n".join(parts)


def _as_dict(doc: KnowledgeDoc, distance: float | None) -> dict:
    return {
        "id": doc.id,
        "title": doc.title,
        "kind": doc.kind,
        "topics": doc.topics,
        "body": doc.body,
        "follow_ups": doc.follow_ups,
        "distance": None if distance is None else round(float(distance), 4),
    }


def retrieve(
    db: Session,
    query: str,
    topics: list[str],
    k: int = DEFAULT_K,
    embed: Callable[[str], list[float]] = embed_query,
) -> tuple[list[dict], str]:
    """
    Returns (docs, method) where method is "vector" or "topic" (fallback).
    `embed` is injectable so tests can run without calling Gemini.
    """
    try:
        vector = embed(query)
    except Exception as exc:  # any embedding failure → degrade, never fail the interview turn
        log.warning("embedding failed, falling back to topic retrieval: %s", exc)
        vector = None

    overlap = KnowledgeDoc.topics.overlap(topics) if topics else literal(False)

    if vector is not None:
        distance = KnowledgeDoc.embedding.cosine_distance(vector)
        rank = distance - case((overlap, TOPIC_BOOST), else_=0.0)
        rows = (
            db.query(KnowledgeDoc, distance)
            .filter(KnowledgeDoc.embedding.isnot(None))
            .order_by(rank)
            .limit(k)
            .all()
        )
        return [_as_dict(doc, dist) for doc, dist in rows], "vector"

    rows = db.query(KnowledgeDoc).filter(overlap).order_by(KnowledgeDoc.id).limit(k).all()
    return [_as_dict(doc, None) for doc in rows], "topic"
