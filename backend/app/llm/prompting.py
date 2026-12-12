"""Build the messages sent to the LLM: versioned rules + numbered sources + the question."""

from functools import lru_cache
from pathlib import Path

from app.llm_gateway.client import Message
from app.retrieval.vector_search import ChunkMatch

PROMPTS_DIR = Path(__file__).parent / "prompts"
ANSWER_PROMPT = "answer_v1"  # change this to try a new prompt version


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


def build_answer_messages(question: str, matches: list[ChunkMatch]) -> list[Message]:
    return [
        {"role": "system", "content": load_prompt(ANSWER_PROMPT)},
        {
            "role": "user",
            "content": f"Sources:\n{format_sources(matches)}\n\nQuestion: {question}",
        },
    ]
