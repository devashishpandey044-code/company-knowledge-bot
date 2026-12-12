"""LLM gateway: one place where the app talks to AI models (through LiteLLM)."""

import threading
from collections.abc import AsyncIterator
from typing import Annotated, Any, Protocol

from fastapi import Depends, HTTPException, Request, status

from app.core.config import Settings

Message = dict[str, str]  # {"role": "system" | "user" | "assistant", "content": "..."}


class LLMError(Exception):
    """The model couldn't be reached, timed out, or returned nothing useful."""


class ChatLLM(Protocol):
    """Anything that can answer chat messages. Tests swap in a fake one."""

    async def complete(self, messages: list[Message]) -> str:
        """The whole answer at once."""
        ...

    def stream(self, messages: list[Message]) -> AsyncIterator[str]:
        """The answer in small pieces, as soon as the model writes them."""
        ...


class LiteLLMChat:
    """Calls the configured model with retries, a timeout, and an optional fallback provider."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._router: Any = None
        self._lock = threading.Lock()

    def _get_router(self) -> Any:
        # Import LiteLLM only when first needed: it's a large library and slow to import
        with self._lock:
            if self._router is None:
                import litellm
                from litellm import Router

                litellm.drop_params = True  # quietly skip settings a model doesn't support

                s = self._settings
                model_list: list[dict[str, Any]] = [
                    {
                        "model_name": "answer",
                        "litellm_params": {"model": s.llm_model, "api_key": s.llm_api_key},
                    }
                ]
                fallbacks: list[dict[str, list[str]]] = []
                if s.llm_fallback_model:
                    model_list.append(
                        {
                            "model_name": "answer-fallback",
                            "litellm_params": {
                                "model": s.llm_fallback_model,
                                "api_key": s.llm_fallback_api_key,
                            },
                        }
                    )
                    fallbacks = [{"answer": ["answer-fallback"]}]

                self._router = Router(
                    model_list=model_list,
                    fallbacks=fallbacks,
                    num_retries=s.llm_max_retries,
                    timeout=s.llm_timeout_seconds,
                )
            return self._router

    def _options(self) -> dict[str, Any]:
        return {
            "model": "answer",
            "temperature": 0.1,  # low = stick to the facts, less "creative"
            "max_tokens": self._settings.llm_max_tokens,
        }

    async def complete(self, messages: list[Message]) -> str:
        try:
            response = await self._get_router().acompletion(messages=messages, **self._options())
        except Exception as exc:
            raise LLMError("The language model is unavailable") from exc

        content = response.choices[0].message.content
        if not content or not content.strip():
            raise LLMError("The language model returned an empty answer")
        return str(content).strip()

    async def stream(self, messages: list[Message]) -> AsyncIterator[str]:
        got_text = False
        try:
            response = await self._get_router().acompletion(
                messages=messages, stream=True, **self._options()
            )
            async for chunk in response:
                # Each chunk carries a few new characters in choices[0].delta.content
                piece = chunk.choices[0].delta.content if chunk.choices else None
                if piece:
                    got_text = True
                    yield piece
        except Exception as exc:
            raise LLMError("The language model is unavailable") from exc
        if not got_text:
            raise LLMError("The language model returned an empty answer")


def get_llm(request: Request) -> ChatLLM:
    llm: ChatLLM | None = getattr(request.app.state, "llm", None)
    if llm is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="The AI model is not set up"
        )
    return llm


LLMDep = Annotated[ChatLLM, Depends(get_llm)]
