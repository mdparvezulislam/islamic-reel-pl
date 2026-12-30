"""Tier 3 (100% Offline Fast Draft): EMTIAZZ Bangla VITS (~1 GB RAM, CPU-ready)."""

from __future__ import annotations

from .base import VoiceSynthesisRequest, VoiceSynthesisResult


class BanglaVitsAdapter:
    adapter_id = "bangla_vits"

    def synthesize(self, request: VoiceSynthesisRequest) -> VoiceSynthesisResult:
        raise NotImplementedError("EMTIAZZ Bangla VITS offline adapter will be implemented in Phase 3.")
