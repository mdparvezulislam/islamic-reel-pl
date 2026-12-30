"""Tier 2 (Optional Cloud): ElevenLabs voice adapter."""

from __future__ import annotations

from .base import VoiceSynthesisRequest, VoiceSynthesisResult


class ElevenLabsAdapter:
    adapter_id = "elevenlabs"

    def synthesize(self, request: VoiceSynthesisRequest) -> VoiceSynthesisResult:
        raise NotImplementedError("ElevenLabs optional adapter will be implemented in Phase 3.")
