"""Tier 4 (Optional Local Cloning Plugin, consent-only): Chatterbox Bangla LoRA.

HARD RULE: Never clone any real Islamic scholar's voice without explicit written consent.
"""

from __future__ import annotations

from .base import VoiceSynthesisRequest, VoiceSynthesisResult


class ChatterboxBnAdapter:
    adapter_id = "chatterbox_bn"

    def synthesize(self, request: VoiceSynthesisRequest) -> VoiceSynthesisResult:
        if not request.text_bn_phonetic.strip():
            raise ValueError("Empty Bangla script text.")
        raise NotImplementedError("Consent-only Chatterbox Bangla LoRA plugin lands in Phase 3/4.")
