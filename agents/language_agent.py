"""
agents/language_agent.py — Multilingual Understanding Agent
===========================================================
Phase 3: Accepts raw user input (any language), returns structured LanguageAnalysis.
"""

from __future__ import annotations

import logging

from langchain_core.prompts import ChatPromptTemplate

from prompts.language_prompt import LANGUAGE_SYSTEM_PROMPT, LANGUAGE_USER_TEMPLATE
from schemas.task_schema import LanguageAnalysis
from services.gemini_service import GeminiService, GeminiServiceError
from services.safety_service import check_input_safety

logger = logging.getLogger(__name__)


class LanguageAgent:
    """
    Multilingual Understanding Agent.

    Uses Gemini to detect language, correct input, normalize to English,
    and extract intent. Runs safety/injection checks before calling LLM.
    """

    def __init__(self, gemini_service: GeminiService) -> None:
        self._gemini = gemini_service

    def analyze(self, raw_input: str) -> LanguageAnalysis:
        """
        Analyze raw user input for language, corrections, intent, and ambiguity.

        Parameters
        ----------
        raw_input : str
            Unprocessed text from the user.

        Returns
        -------
        LanguageAnalysis
            Structured language analysis.
        """
        # 1. Safety check (prompt injection) before sending to LLM
        safety = check_input_safety(raw_input)
        input_to_process = safety.sanitized_input if safety.has_prompt_injection else raw_input

        if safety.has_prompt_injection:
            logger.warning(
                "Prompt injection detected in language agent input. Sanitized. Patterns: %s",
                safety.injection_details,
            )

        # 2. Build prompt and call Gemini with structured output
        try:
            user_message = LANGUAGE_USER_TEMPLATE.format(user_input=input_to_process)
            result: LanguageAnalysis = self._gemini.structured_call(
                LanguageAnalysis,
                LANGUAGE_SYSTEM_PROMPT,
                user_message,
            )
            # Always preserve the ORIGINAL input (not sanitized version)
            result = result.model_copy(update={"original_input": raw_input})
            logger.info(
                "Language analysis complete: lang=%s, intent=%s, ambiguous=%s",
                result.detected_language,
                result.detected_intent,
                result.is_ambiguous,
            )
            return result

        except GeminiServiceError as exc:
            logger.error("Language agent Gemini call failed: %s", exc)
            # Do NOT mask AI service unavailability as user ambiguity
            return LanguageAnalysis(
                original_input=raw_input,
                detected_language="Unknown",
                is_mixed_language=False,
                has_spelling_errors=False,
                has_grammar_errors=False,
                corrected_text=raw_input,
                normalized_english=raw_input,
                detected_intent="AI language analysis temporarily unavailable.",
                is_ambiguous=False,
                ambiguity_reason=None,
                clarification_question=None,
                service_error=True,
                error_message=str(exc),
            )
