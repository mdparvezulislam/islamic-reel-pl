"""Modular Voice Adapters for Human Alim-tone Bangladeshi Bangla narration.

Verified tiers (see docs/VERIFIED_MODELS_AND_LICENSES.md):
- Tier 1 (Primary): gemini_tts — `gemini-3.8-flash-tts` (`bn-BD`, `v1beta`, `speech_metadata`)
- Tier 2 (Cloud Pro): elevenlabs_v3 — strictly locked to `eleven_v3`
- Tier 3 (Free Male Draft): edge_tts — `bn-BD-PradeepNeural`
- Tier 4 (Consent-Only Plugin): banglabox_bn — `EMTIAZZ/banglabox-bangladeshi-bangla-tts` (MIT)
"""

from .banglabox_bn import BanglaBoxBnAdapter
from .base import VoiceAdapter, VoiceSynthesisRequest, VoiceSynthesisResult
from .chatterbox_bn import ChatterboxBnAdapter
from .edge_tts_adapter import EdgeTtsAdapter
from .elevenlabs_v3 import ElevenLabsV3Adapter
from .gemini_tts import GeminiTtsAdapter

__all__ = [
    "BanglaBoxBnAdapter",
    "ChatterboxBnAdapter",
    "EdgeTtsAdapter",
    "ElevenLabsV3Adapter",
    "GeminiTtsAdapter",
    "VoiceAdapter",
    "VoiceSynthesisRequest",
    "VoiceSynthesisResult",
]
