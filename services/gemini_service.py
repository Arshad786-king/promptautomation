"""
services/gemini_service.py — Reusable Gemini / LangChain Service
=================================================================
Wraps ChatGoogleGenerativeAI with:
  - Automatic retry (tenacity) for rate limits and transient errors
  - Structured output via .with_structured_output(PydanticModel)
  - Plain text generation for narrative outputs
  - Comprehensive error handling

Security:
  - API key loaded from Settings, never hardcoded.
  - Internal exceptions never exposed verbatim to end users.
"""

from __future__ import annotations

import logging
from typing import Any, Type, TypeVar

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, ValidationError
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from config import get_settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

# Network/timeout exceptions that always warrant an automatic retry
_RETRYABLE_TYPES = (
    ConnectionError,
    TimeoutError,
    OSError,
)


def _is_retryable_exception(exc: BaseException) -> bool:
    """Retry only transient network, timeout, rate-limit (429), or 503 overload errors."""
    if isinstance(exc, _RETRYABLE_TYPES):
        return True
    msg = f"{type(exc).__name__} {exc}".lower()
    if any(perm in msg for perm in ("404", "not_found", "401", "403", "api_key_invalid", "permission_denied")):
        return False
    return any(tok in msg for tok in ("429", "503", "unavailable", "resource_exhausted", "rate limit", "deadline", "timed out"))


def _classify_gemini_error(exc: Exception) -> str:
    """Return a clear, safe user-facing error message without leaking keys or raw traces."""
    raw = f"{type(exc).__name__} {exc}".lower()
    if "429" in raw or "resource_exhausted" in raw or "rate" in raw:
        return "AI service rate limit reached. Please wait a moment and try again."
    if "503" in raw or "unavailable" in raw or "high demand" in raw:
        return "The configured Gemini model is temporarily overloaded (503). Please try again shortly."
    if "404" in raw or "not_found" in raw or "no longer available" in raw:
        return "Configured Gemini model is unavailable. Check GEMINI_MODEL in your .env configuration."
    if "401" in raw or "403" in raw or "api_key" in raw or "permission" in raw:
        return "Gemini API authentication failed. Please verify GOOGLE_API_KEY in .env."
    if "timeout" in raw or "deadline" in raw:
        return "AI request timed out. Please try again."
    if isinstance(exc, ValidationError):
        return "AI returned an unexpected response structure. Please try again."
    return f"AI analysis failed. Please try again. (Internal: {type(exc).__name__})"


def _build_llm() -> ChatGoogleGenerativeAI:
    """Instantiate ChatGoogleGenerativeAI from application settings."""
    cfg = get_settings()
    return ChatGoogleGenerativeAI(
        model=cfg.gemini_model,
        google_api_key=cfg.google_api_key,
        temperature=cfg.gemini_temperature,
        max_output_tokens=cfg.gemini_max_output_tokens,
        timeout=cfg.gemini_timeout_seconds,
        max_retries=1,
    )


class GeminiService:
    """
    Singleton-like service for all Gemini interactions.

    Usage
    -----
    svc = GeminiService()

    # Structured output:
    result: MyModel = svc.structured_call(MyModel, system_prompt, user_prompt)

    # Plain text:
    text: str = svc.text_call(system_prompt, user_prompt)
    """

    def __init__(self) -> None:
        self._llm = _build_llm()
        logger.info("GeminiService initialised with model=%s", get_settings().gemini_model)

    # ── Structured output ─────────────────────────────────────────────────────

    @retry(
        retry=retry_if_exception(_is_retryable_exception),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        stop=stop_after_attempt(3),
        reraise=True,
    )
    def _invoke_structured(
        self,
        output_schema: Type[T],
        system_prompt: str,
        user_prompt: str,
    ) -> T:
        structured_llm = self._llm.with_structured_output(output_schema)
        prompt = ChatPromptTemplate.from_messages(
            [("system", system_prompt), ("human", "{input}")]
        )
        chain = prompt | structured_llm
        result = chain.invoke({"input": user_prompt})
        if result is None:
            raise ValueError(f"Empty structured response for schema {output_schema.__name__}")
        return result  # type: ignore[return-value]

    def structured_call(
        self,
        output_schema: Type[T],
        system_prompt: str,
        user_prompt: str,
    ) -> T:
        """
        Call Gemini and parse the response into a Pydantic model.
        """
        try:
            result = self._invoke_structured(output_schema, system_prompt, user_prompt)
            logger.debug("structured_call succeeded for schema=%s", output_schema.__name__)
            return result
        except Exception as exc:
            logger.error("structured_call failed (%s): %s", type(exc).__name__, exc, exc_info=True)
            raise GeminiServiceError(_classify_gemini_error(exc)) from exc

    # ── Plain text output ─────────────────────────────────────────────────────

    @retry(
        retry=retry_if_exception(_is_retryable_exception),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        stop=stop_after_attempt(3),
        reraise=True,
    )
    def _invoke_text(self, system_prompt: str, user_prompt: str) -> str:
        prompt = ChatPromptTemplate.from_messages(
            [("system", system_prompt), ("human", "{input}")]
        )
        chain = prompt | self._llm | StrOutputParser()
        result: str = chain.invoke({"input": user_prompt})
        if not result or not result.strip():
            raise ValueError("Empty text response from Gemini")
        return result

    def text_call(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> str:
        """
        Call Gemini and return a plain text string.
        """
        try:
            result = self._invoke_text(system_prompt, user_prompt)
            logger.debug("text_call succeeded, response_length=%d", len(result))
            return result
        except Exception as exc:
            logger.error("text_call failed (%s): %s", type(exc).__name__, exc, exc_info=True)
            raise GeminiServiceError(_classify_gemini_error(exc)) from exc

    # ── Multi-turn conversation ───────────────────────────────────────────────

    def conversation_call(
        self,
        system_prompt: str,
        conversation_history: list[dict[str, str]],
        new_user_message: str,
    ) -> str:
        """
        Call Gemini with multi-turn conversation history.
        """
        try:
            messages: list[Any] = [SystemMessage(content=system_prompt)]
            for entry in conversation_history:
                role = entry.get("role", "human")
                content = entry.get("content", "")
                if role == "human":
                    messages.append(HumanMessage(content=content))
                elif role in ("ai", "assistant"):
                    messages.append(AIMessage(content=content))
            messages.append(HumanMessage(content=new_user_message))
            response = self._llm.invoke(messages)
            return str(response.content)
        except Exception as exc:
            logger.error("conversation_call failed (%s): %s", type(exc).__name__, exc, exc_info=True)
            raise GeminiServiceError(_classify_gemini_error(exc)) from exc


class GeminiServiceError(Exception):
    """Raised when a Gemini API call fails after retries."""
    pass
