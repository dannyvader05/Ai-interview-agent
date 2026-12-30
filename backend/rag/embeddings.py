"""
The embedding model. Documents and queries are embedded with different task types
(RETRIEVAL_DOCUMENT vs RETRIEVAL_QUERY), which Gemini tunes for asymmetric search:
a short question should land near the longer note that answers it.
"""
import os
from functools import lru_cache

from dotenv import load_dotenv
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from models import EMBEDDING_DIM

load_dotenv()


@lru_cache(maxsize=1)
def _model() -> GoogleGenerativeAIEmbeddings:
    return GoogleGenerativeAIEmbeddings(
        model=os.getenv("EMBEDDING_MODEL", "gemini-embedding-001"),
        google_api_key=os.getenv("GOOGLE_API_KEY"),
    )


def embed_documents(texts: list[str]) -> list[list[float]]:
    return _model().embed_documents(texts, output_dimensionality=EMBEDDING_DIM)


def embed_query(text: str) -> list[float]:
    return _model().embed_query(text, output_dimensionality=EMBEDDING_DIM)
