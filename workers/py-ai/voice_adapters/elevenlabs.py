"""DEPRECATED shim — use `elevenlabs_v3.ElevenLabsV3Adapter` (`eleven_v3` ONLY)."""

from __future__ import annotations

import warnings

from .elevenlabs_v3 import (
    BLOCKED_MODELS,
    LOCKED_MODEL_ID,
    ElevenLabsV3Adapter,
    validate_elevenlabs_model,
)


class ElevenLabsAdapter(ElevenLabsV3Adapter):
    """Deprecated alias that still enforces `model_id='eleven_v3'`."""

    adapter_id = "elevenlabs_v3"

    def __init__(self, voice_id: str | None = None, model_id: str = LOCKED_MODEL_ID) -> None:
        warnings.warn(
            "ElevenLabsAdapter is deprecated; import ElevenLabsV3Adapter from voice_adapters.elevenlabs_v3.",
            DeprecationWarning,
            stacklevel=2,
        )
        super().__init__(voice_id=voice_id, model_id=model_id)


__all__ = [
    "BLOCKED_MODELS",
    "LOCKED_MODEL_ID",
    "ElevenLabsAdapter",
    "ElevenLabsV3Adapter",
    "validate_elevenlabs_model",
]
