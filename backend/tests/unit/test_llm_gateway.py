"""The real LiteLLM gateway, with LiteLLM's built-in mock instead of a real provider."""

import asyncio

import pytest
from litellm import Router

from app.core.config import Settings
from app.llm_gateway.client import LiteLLMChat, LLMError


def _gateway(mock_response: str) -> LiteLLMChat:
    gateway = LiteLLMChat(Settings(llm_api_key="test-key", llm_max_retries=0))
    # mock_response makes LiteLLM pretend to be the provider: no network, no real key, no cost
    gateway._router = Router(
        model_list=[
            {
                "model_name": "answer",
                "litellm_params": {
                    "model": "groq/openai/gpt-oss-20b",
                    "api_key": "test-key",
                    "mock_response": mock_response,
                },
            }
        ],
        num_retries=0,
    )
    return gateway


def _collect(gateway: LiteLLMChat) -> list[str]:
    async def run() -> list[str]:
        return [piece async for piece in gateway.stream([{"role": "user", "content": "Hi"}])]

    return asyncio.run(run())


def test_complete_returns_the_whole_answer() -> None:
    gateway = _gateway("Employees get 12 casual leaves [1].")
    answer = asyncio.run(gateway.complete([{"role": "user", "content": "Hi"}]))
    assert answer == "Employees get 12 casual leaves [1]."


def test_stream_returns_the_answer_in_several_pieces() -> None:
    pieces = _collect(_gateway("Employees get 12 casual leaves per year [1]."))
    assert len(pieces) > 1
    assert "".join(pieces) == "Employees get 12 casual leaves per year [1]."


def test_provider_failure_becomes_an_llm_error() -> None:
    with pytest.raises(LLMError):
        _collect(_gateway("litellm.InternalServerError"))
