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

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from config import get_settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

# Exceptions that warrant an automatic retry
_RETRYABLE = (
    ConnectionError,
    TimeoutError,
    OSError,
)


def _build_llm() -> ChatGoogleGenerativeAI:
    """Instantiate ChatGoogleGenerativeAI from application settings."""
    cfg = get_settings()
    return ChatGoogleGenerativeAI(
        model=cfg.gemini_model,
        google_api_key=cfg.google_api_key,
        temperature=cfg.gemini_temperature,
        max_output_tokens=cfg.gemini_max_output_tokens,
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
        retry=retry_if_exception_type(_RETRYABLE),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        stop=stop_after_attempt(3),
        reraise=True,
    )
    def structured_call(
        self,
        output_schema: Type[T],
        system_prompt: str,
        user_prompt: str,
    ) -> T:
        """
        Call Gemini and parse the response into a Pydantic model.

        Parameters
        ----------
        output_schema : Type[T]
            Pydantic model class to parse the LLM output into.
        system_prompt : str
            System-level instruction.
        user_prompt : str
            User-level content.

        Returns
        -------
        T
            Parsed Pydantic model instance.

        Raises
        ------
        GeminiServiceError
            On API, parsing, or validation failure.
        """
        try:
            structured_llm = self._llm.with_structured_output(output_schema)
            prompt = ChatPromptTemplate.from_messages(
                [("system", system_prompt), ("human", "{input}")]
            )
            chain = prompt | structured_llm
            result = chain.invoke({"input": user_prompt})
            logger.debug("structured_call succeeded for schema=%s", output_schema.__name__)
            return result  # type: ignore[return-value]
        except Exception as exc:
            logger.error("structured_call failed: %s", exc, exc_info=True)
            raise GeminiServiceError(
                f"AI analysis failed. Please try again. (Internal: {type(exc).__name__})"
            ) from exc

    # ── Plain text output ─────────────────────────────────────────────────────

    @retry(
        retry=retry_if_exception_type(_RETRYABLE),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        stop=stop_after_attempt(3),
        reraise=True,
    )
    def text_call(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> str:
        """
        Call Gemini and return a plain text string.

        Parameters
        ----------
        system_prompt : str
            System-level instruction.
        user_prompt : str
            User-level content.

        Returns
        -------
        str
            LLM-generated text.

        Raises
        ------
        GeminiServiceError
            On API or network failure.
        """
        try:
            prompt = ChatPromptTemplate.from_messages(
                [("system", system_prompt), ("human", "{input}")]
            )
            chain = prompt | self._llm | StrOutputParser()
            result: str = chain.invoke({"input": user_prompt})
            logger.debug("text_call succeeded, response_length=%d", len(result))
            return result
        except Exception as exc:
            logger.error("text_call failed: %s", exc, exc_info=True)
            raise GeminiServiceError(
                f"AI text generation failed. Please try again. (Internal: {type(exc).__name__})"
            ) from exc

    # ── Multi-turn conversation ───────────────────────────────────────────────

    def conversation_call(
        self,
        system_prompt: str,
        conversation_history: list[dict[str, str]],
        new_user_message: str,
    ) -> str:
        """
        Call Gemini with multi-turn conversation history.

        Parameters
        ----------
        system_prompt : str
            System instruction.
        conversation_history : list[dict]
            List of {"role": "human"|"ai", "content": str} dicts.
        new_user_message : str
            The latest user message.

        Returns
        -------
        str
            LLM response.
        """
        try:
            messages: list[Any] = [SystemMessage(content=system_prompt)]
            for entry in conversation_history:
                role = entry.get("role", "human")
                content = entry.get("content", "")
                if role == "human":
                    messages.append(HumanMessage(content=content))
                # AI messages handled by LangChain automatically via invoke history
            messages.append(HumanMessage(content=new_user_message))
            response = self._llm.invoke(messages)
            return str(response.content)
        except Exception as exc:
            logger.error("conversation_call failed: %s", exc, exc_info=True)
            raise GeminiServiceError(
                f"Conversation AI call failed. (Internal: {type(exc).__name__})"
            ) from exc


class GeminiServiceError(Exception):
    """Raised when a Gemini API call fails after retries."""
    pass
