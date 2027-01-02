"""Tier 2 (Cloud Pro Male Alim): ElevenLabs v3 adapter (`eleven_v3` ONLY).

HARD LOCK: Strictly forbids `eleven_multilingual_v2` and `eleven_flash_v2_5`
because verified documentation confirms neither model supports Bengali (bn).
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
import wave
from typing import Any

from .base import VoiceSynthesisRequest, VoiceSynthesisResult

LOCKED_MODEL_ID = "eleven_v3"
BLOCKED_MODELS: frozenset[str] = frozenset({"eleven_multilingual_v2", "eleven_flash_v2_5"})
ELEVENLABS_API_BASE = "https://api.elevenlabs.io/v1/text-to-speech"


def validate_elevenlabs_model(model_id: str) -> str:
    """Enforce that ONLY `eleven_v3` is allowed for Bengali Hadith narration."""
    normalized = (model_id or "").strip()
    if normalized in BLOCKED_MODELS:
        raise ValueError(
            f"ElevenLabs model '{normalized}' is BLOCKED: verified it does NOT support Bengali (bn). "
            f"You must use '{LOCKED_MODEL_ID}'."
        )
    if normalized != LOCKED_MODEL_ID:
        raise ValueError(
            f"Unsupported ElevenLabs model '{normalized}'. Strictly locked to '{LOCKED_MODEL_ID}' "
            "for verified Bengali support."
        )
    return normalized


class ElevenLabsV3Adapter:
    adapter_id = "elevenlabs_v3"

    def __init__(self, voice_id: str | None = None, model_id: str = LOCKED_MODEL_ID) -> None:
        self.model_id = validate_elevenlabs_model(model_id)
        self.voice_id = voice_id or os.environ.get("ELEVENLABS_VOICE_ID", "").strip()

    def build_request(self, request: VoiceSynthesisRequest) -> dict[str, Any]:
        text = request.text_bn_phonetic.strip()
        if not text:
            raise ValueError("Empty Bangla script text.")
        model_id = validate_elevenlabs_model(request.model_id or self.model_id)
        voice_id = (request.voice_id or self.voice_id or "").strip()
        return {
            "endpoint": f"{ELEVENLABS_API_BASE}/{voice_id}" if voice_id else ELEVENLABS_API_BASE,
            "voice_id": voice_id,
            "payload": {
                "text": text,
                "model_id": model_id,
                "language_code": "bn",
                "voice_settings": {
                    "stability": 0.55,
                    "similarity_boost": 0.78,
                    "style": 0.25,
                },
            },
        }

    def synthesize(self, request: VoiceSynthesisRequest) -> VoiceSynthesisResult:
        req = self.build_request(request)
        api_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError(
                "ELEVENLABS_API_KEY is not set. Configure ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID "
                f"to synthesize with '{LOCKED_MODEL_ID}'."
            )
        if not req["voice_id"]:
            raise ValueError("ElevenLabs voice_id is required (set on adapter, request, or ELEVENLABS_VOICE_ID).")

        body = json.dumps(req["payload"]).encode("utf-8")
        http_req = urllib.request.Request(
            f"{req['endpoint']}?output_format=pcm_24000",
            data=body,
            headers={
                "Content-Type": "application/json",
                "xi-api-key": api_key,
                "Accept": "application/octet-stream",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(http_req, timeout=120) as resp:
                pcm_bytes = resp.read()
        except urllib.error.URLError as exc:
            raise RuntimeError(f"ElevenLabs v3 API error: {exc}") from exc

        request.output_wav.parent.mkdir(parents=True, exist_ok=True)
        # Wrap raw 24kHz 16-bit mono PCM in a valid RIFF WAV header
        sample_rate = 24000
        with wave.open(str(request.output_wav), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(pcm_bytes)
        duration_sec = round(len(pcm_bytes) / float(sample_rate * 2), 3)
        return VoiceSynthesisResult(
            adapter_id=self.adapter_id,
            output_wav=request.output_wav,
            duration_sec=duration_sec,
            status="ok",
            model_id=LOCKED_MODEL_ID,
            voice_id=req["voice_id"],
        )
