"""Build the messages sent to the LLM: versioned rules, earlier chat, sources, question."""

from functools import lru_cache
from pathlib import Path

from app.llm.citations import remove_citation_marks
from app.llm_gateway.client import Message
from app.retrieval.vector_search import ChunkMatch

PROMPTS_DIR = Path(__file__).parent / "prompts"
ANSWER_PROMPT = "answer_v3"  # v3: clearer language rule (found by the answer evaluation)


@lru_cache
def load_prompt(name: str) -> str:
    return (PROMPTS_DIR / f"{name}.txt").read_text(encoding="utf-8").strip()


def format_sources(matches: list[ChunkMatch]) -> str:
    """Number each chunk and wrap it in <source> tags so the model treats it as data."""
    return "\n\n".join(
        f'<source id="{number}" file="{match.filename}" page="{match.page_number or "-"}">\n'
        f"{match.content}\n"
        "</source>"
        for number, match in enumerate(matches, start=1)
    )


def build_answer_messages(
    question: str, matches: list[ChunkMatch], history: list[Message] | None = None
) -> list[Message]:
    """System rules, then earlier messages (if any), then the sources and the new question."""
    earlier: list[Message] = [
        {"role": message["role"], "content": remove_citation_marks(message["content"])}
        for message in history or []
    ]
    return [
        {"role": "system", "content": load_prompt(ANSWER_PROMPT)},
        *earlier,
        {
            "role": "user",
            "content": f"Sources:\n{format_sources(matches)}\n\nQuestion: {question}",
        },
    ]
