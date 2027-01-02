"""The one place the chat model is configured (used by the API and the eval runner)."""
import os

from langchain_google_genai import ChatGoogleGenerativeAI


def make_llm() -> ChatGoogleGenerativeAI:
    # Model name from .env so a deprecated or overloaded model can be swapped without a code change.
    # The defaults (no timeout, 6 retries with backoff) made a busy model hang a request for
    # minutes; a bounded timeout turns that into a clear 503 the UI can show.
    return ChatGoogleGenerativeAI(
        model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
        google_api_key=os.getenv("GOOGLE_API_KEY"),
        timeout=60,
        max_retries=2,
    )
