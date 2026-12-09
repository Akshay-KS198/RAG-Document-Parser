"""LLM access (OpenAI or Anthropic) with graceful behaviour when no API key is set."""
from functools import lru_cache

from app import config

SYSTEM_PROMPT = """You are a careful document question-answering assistant.
Use only the supplied context. Never invent facts or sources.
If the context is insufficient, say that you do not know based on the provided documents.
Be concise, and cite source filenames (and page numbers when shown) in your answer."""

CONDENSE_PROMPT = """Given the conversation so far and a follow-up question, rewrite the
follow-up as a single standalone question that can be understood without the conversation.
Return only the rewritten question. If it is already standalone, return it unchanged."""


def provider_status(provider: str | None = None) -> tuple[bool, str]:
    """(ready, message) for the chosen provider."""
    provider = (provider or config.LLM_PROVIDER).lower()
    if provider == "openai":
        key, name = config.OPENAI_API_KEY, "OPENAI_API_KEY"
    elif provider == "anthropic":
        key, name = config.ANTHROPIC_API_KEY, "ANTHROPIC_API_KEY"
    else:
        return False, "LLM_PROVIDER must be 'openai' or 'anthropic'."
    if not key:
        return False, f"{name} is not set in .env"
    return True, f"{provider} ready"


@lru_cache(maxsize=2)
def _client(provider: str):
    if provider == "openai":
        from openai import OpenAI
        return OpenAI(api_key=config.OPENAI_API_KEY)
    from anthropic import Anthropic
    return Anthropic(api_key=config.ANTHROPIC_API_KEY)


def _complete(system: str, user: str, provider: str | None, max_tokens: int = 1200) -> str:
    provider = (provider or config.LLM_PROVIDER).lower()
    ready, message = provider_status(provider)
    if not ready:
        raise RuntimeError(message)
    if provider == "openai":
        result = _client(provider).chat.completions.create(
            model=config.OPENAI_MODEL,
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": user}],
            temperature=0,
            max_tokens=max_tokens,
        )
        return (result.choices[0].message.content or "").strip()
    result = _client(provider).messages.create(
        model=config.ANTHROPIC_MODEL,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    return "\n".join(b.text for b in result.content if getattr(b, "type", "") == "text").strip()


def generate_answer(question: str, context: str, provider: str | None = None) -> str:
    if not context.strip():
        return "I could not find relevant information in the indexed documents."
    prompt = (f"Context:\n{context}\n\nQuestion:\n{question}\n\n"
              "Answer using only the context above.")
    return _complete(SYSTEM_PROMPT, prompt, provider)


def condense_question(question: str, history: list[dict], provider: str | None = None) -> str:
    """Turn a follow-up ("what about its limits?") into a standalone retrieval query."""
    if not history:
        return question
    turns = history[-2 * config.HISTORY_TURNS:]
    transcript = "\n".join(f"{t['role'].capitalize()}: {t['content']}" for t in turns)
    rewritten = _complete(CONDENSE_PROMPT,
                          f"Conversation:\n{transcript}\n\nFollow-up question: {question}",
                          provider, max_tokens=200)
    return rewritten or question
