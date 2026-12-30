"""Modular Voice Adapters for Human Alim-tone Bangladeshi Bangla narration.

Adapters:
- Tier 1 (Primary): gemini_tts — Gemini Native TTS API with Alim style prompt
- Tier 2 (Optional Cloud): elevenlabs — Licensed/authorized voice
- Tier 3 (100% Offline Draft): bangla_vits — EMTIAZZ Bangla VITS (~1 GB RAM, CPU-ready)
- Tier 4 (Optional Plugin, consent-only): chatterbox_bn — Chatterbox Bangla LoRA
"""

from .base import VoiceAdapter, VoiceSynthesisRequest, VoiceSynthesisResult

__all__ = ["VoiceAdapter", "VoiceSynthesisRequest", "VoiceSynthesisResult"]
