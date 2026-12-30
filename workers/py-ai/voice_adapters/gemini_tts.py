"""Tier 1 (Primary): Gemini Native TTS API adapter with Alim-tone style prompting."""

from __future__ import annotations

from .base import VoiceSynthesisRequest, VoiceSynthesisResult


class GeminiTtsAdapter:
    adapter_id = "gemini_tts"

    def synthesize(self, request: VoiceSynthesisRequest) -> VoiceSynthesisResult:
        raise NotImplementedError("Gemini Native TTS synthesis will be implemented in Phase 3.")
