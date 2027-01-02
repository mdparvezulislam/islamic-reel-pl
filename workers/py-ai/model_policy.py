"""Centralized, Audited AI Model Policy for islamic-reel-pl (`hms`).

Single source of truth for all Gemini, ElevenLabs, Edge-TTS, and Ollama model IDs
so scripts, OCR, TTS, and QA critic never drift across files.
"""

from __future__ import annotations

from typing import Final

# Voice / TTS Tiers
PRIMARY_TTS_MODEL: Final[str] = "gemini-3.8-flash-tts"
FALLBACK_TTS_MODEL: Final[str] = "gemini-3.8-flash-lite-tts"
TTS_MODELS_CHAIN: Final[tuple[str, ...]] = (PRIMARY_TTS_MODEL, FALLBACK_TTS_MODEL)
APPROVED_GEMINI_VOICES: Final[frozenset[str]] = frozenset({"Charon", "Fenrir", "Puck"})

CLOUD_PRO_TTS_MODEL: Final[str] = "eleven_v3"
DRAFT_TTS_MODEL: Final[str] = "edge-tts"
DRAFT_TTS_VOICE: Final[str] = "bn-BD-PradeepNeural"

# Script Director & Copywriter LLM Chain
SCRIPT_MODELS_CHAIN: Final[tuple[str, ...]] = (
    "gemini-3.8-flash",
    "gemini-3.8-flash-lite",
    "gemini-3.5-flash-lite",
)

# Vision OCR & QA Critique Chain
OCR_VISION_MODEL: Final[str] = "gemini-3.8-flash"
OCR_VISION_FALLBACK: Final[str] = "gemini-3.5-flash-lite"
QA_VISION_CRITIC_MODEL: Final[str] = "gemini-3.8-flash"

# Image Plate Generation
IMAGE_PLATE_MODEL: Final[str] = "gemini-nano-banana-3"

# Local Ollama Models (always keep_alive="0s" on M1 8GB)
LOCAL_BRAIN_MODEL: Final[str] = "qwen3.5:4b"
EMBEDDING_MODEL: Final[str] = "bge-m3"
EMBEDDING_DIM: Final[int] = 1024

# ASR Alignment
WHISPER_BN_MODEL: Final[str] = "mozilla-ai/whisper-large-v3-turbo-bn"
WHISPER_BN_LICENSE: Final[str] = "apache-2.0"
