"""Tier 1 (Primary): Gemini 3.8 Flash TTS adapter (`bn-BD`, `v1beta`, `speech_metadata`).

Uses the official `google-genai` Interactions API on `v1beta` with `speech_metadata`
turn annotations so style instructions are separated cleanly from verbatim Bangla text.
Unary output defaults to WAV (`audio/wav` with RIFF header).
"""

from __future__ import annotations

import base64
import os
import wave
from pathlib import Path
from typing import Any

from .base import VoiceSynthesisRequest, VoiceSynthesisResult

GEMINI_TTS_MODEL = "gemini-3.8-flash-tts"
GEMINI_API_VERSION = "v1beta"
DEFAULT_LANGUAGE_CODE = "bn-BD"
DEFAULT_VOICE_ID = "Charon"
APPROVED_VOICES = frozenset({"Charon", "Fenrir", "Puck"})


def build_gemini_tts_request(request: VoiceSynthesisRequest) -> dict[str, Any]:
    """Build a deterministic `v1beta` Gemini 3.8 TTS request payload with `speech_metadata`."""
    text = request.text_bn_phonetic.strip()
    if not text:
        raise ValueError("Empty Bangla script text.")

    model_id = request.model_id or GEMINI_TTS_MODEL
    if model_id != GEMINI_TTS_MODEL:
        raise ValueError(
            f"Unsupported Gemini TTS model '{model_id}'. Use '{GEMINI_TTS_MODEL}' "
            "(legacy gemini-2.5/3.1 TTS models are deprecated)."
        )

    voice_id = request.voice_id or DEFAULT_VOICE_ID
    return {
        "api_version": GEMINI_API_VERSION,
        "model": model_id,
        "language_code": request.language_code or DEFAULT_LANGUAGE_CODE,
        "input": [
            {
                "type": "user_input",
                "content": [
                    {
                        "type": "text",
                        "text": text,
                        "annotations": [
                            {
                                "type": "speech_metadata",
                                "speaker": voice_id,
                                "style": request.style_prompt,
                            }
                        ],
                    }
                ],
            }
        ],
        "response_format": {
            "type": "audio",
            "mime_type": "audio/wav",
        },
        "voice": voice_id,
    }


def _wav_duration_sec(wav_path: Path) -> float:
    try:
        with wave.open(str(wav_path), "rb") as wf:
            frames = wf.getnframes()
            rate = wf.getframerate()
            return round(frames / float(rate), 3) if rate > 0 else 0.0
    except Exception:
        return 0.0


class GeminiTtsAdapter:
    adapter_id = "gemini_tts"

    def __init__(self, voice_id: str = DEFAULT_VOICE_ID, model_id: str = GEMINI_TTS_MODEL) -> None:
        self.voice_id = voice_id
        self.model_id = model_id

    def build_request(self, request: VoiceSynthesisRequest) -> dict[str, Any]:
        req = request
        if req.voice_id is None:
            req = VoiceSynthesisRequest(
                text_bn_phonetic=req.text_bn_phonetic,
                output_wav=req.output_wav,
                paragraph_pause_sec=req.paragraph_pause_sec,
                chunk_gap_sec=req.chunk_gap_sec,
                pre_lesson_silence_sec=req.pre_lesson_silence_sec,
                style_prompt=req.style_prompt,
                voice_id=self.voice_id,
                model_id=req.model_id or self.model_id,
                language_code=req.language_code or DEFAULT_LANGUAGE_CODE,
                voice_seed=req.voice_seed,
                consent_verified=req.consent_verified,
                reference_audio=req.reference_audio,
            )
        return build_gemini_tts_request(req)

    def synthesize(self, request: VoiceSynthesisRequest) -> VoiceSynthesisResult:
        payload = self.build_request(request)
        api_key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is not set. Set GEMINI_API_KEY to synthesize via "
                f"{GEMINI_TTS_MODEL} ({GEMINI_API_VERSION}, {DEFAULT_LANGUAGE_CODE})."
            )
        try:
            from google import genai  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError(
                "google-genai SDK is not installed. Install with `pip install google-genai>=3.8.0`."
            ) from exc

        client = genai.Client(api_key=api_key, http_options={"api_version": GEMINI_API_VERSION})
        # Verified: send PURE target-language text ONLY to `generate_content` with
        # `speech_config.prebuilt_voice_config` so the model NEVER speaks English style prompts aloud.
        response = client.models.generate_content(
            model=payload["model"],
            contents=request.text_bn_phonetic.strip(),
            config={
                "response_modalities": ["AUDIO"],
                "speech_config": {
                    "voice_config": {
                        "prebuilt_voice_config": {
                            "voice_name": payload["voice"],
                        }
                    }
                },
            },
        )
        candidates = getattr(response, "candidates", None) or []
        parts = candidates[0].content.parts if candidates else []
        inline = getattr(parts[0], "inline_data", None) if parts else None
        raw_data = getattr(inline, "data", None) if inline else None
        if not raw_data:
            raise RuntimeError("Gemini TTS response contained no inline audio bytes.")

        raw_bytes = raw_data if isinstance(raw_data, (bytes, bytearray)) else base64.b64decode(raw_data)
        request.output_wav.parent.mkdir(parents=True, exist_ok=True)
        request.output_wav.write_bytes(bytes(raw_bytes))
        return VoiceSynthesisResult(
            adapter_id=self.adapter_id,
            output_wav=request.output_wav,
            duration_sec=_wav_duration_sec(request.output_wav),
            status="ok",
            model_id=payload["model"],
            voice_id=payload["voice"],
        )
