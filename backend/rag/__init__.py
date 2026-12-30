"""
Phase 5 RAG over interview concepts (knowledge_base.json → pgvector).

- embeddings.py  the embedding model (Gemini), one place to swap it
- index.py       `python -m rag.index`: embeds the knowledge base into knowledge_docs
- retriever.py   retrieve(): the retriever tool (plain function, MCP-wrappable later)
"""
from .retriever import build_query, retrieval_phase, retrieve

__all__ = ["build_query", "retrieval_phase", "retrieve"]
