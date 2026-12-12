"""Server-Sent Events (SSE): a simple text format for sending a live stream to a browser."""

import json
from typing import Any


def format_sse(event: str, data: dict[str, Any]) -> str:
    """One event: 'event: token' + newline + 'data: {"text": "Hi"}' + a blank line.

    json.dumps writes newlines inside the text as \\n, so an event can never break in half.
    """
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
