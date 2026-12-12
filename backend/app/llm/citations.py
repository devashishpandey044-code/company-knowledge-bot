"""Read the model's answer: which sources did it cite, and did it say "I don't know"?"""

import re

I_DONT_KNOW = "I don't know based on the available documents."

# Matches [1], [12], and also [1, 3]
_CITATION = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
# The same, plus any spaces before it (used to remove citation marks from old answers)
_CITATION_MARK = re.compile(r"\s*\[\d+(?:\s*,\s*\d+)*\]")


def cited_source_numbers(answer: str, source_count: int) -> list[int]:
    """Source numbers cited in the answer, in order, without duplicates or invalid numbers."""
    numbers: list[int] = []
    for group in _CITATION.findall(answer):
        for part in group.split(","):
            number = int(part)
            if 1 <= number <= source_count and number not in numbers:
                numbers.append(number)
    return numbers


def remove_citation_marks(text: str) -> str:
    """'12 leaves [1].' -> '12 leaves.' Old [n] numbers mean nothing in a new question."""
    return _CITATION_MARK.sub("", text).strip()


def is_dont_know(answer: str) -> bool:
    normalized = answer.strip().lower().replace("\u2019", "'")  # treat ’ like '
    return normalized.startswith("i don't know")
