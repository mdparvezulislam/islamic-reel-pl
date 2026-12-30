"""Tier 3 (Free Fast Male Draft): Microsoft Edge TTS adapter (`bn-BD-PradeepNeural`)."""

from __future__ import annotations

import asyncio

from .base import VoiceSynthesisRequest, VoiceSynthesisResult

DEFAULT_VOICE = "bn-BD-PradeepNeural"
EXCLUDED_FEMALE_VOICES: frozenset[str] = frozenset({"bn-BD-NabanitaNeural", "bn-IN-TanishaaNeural"})


class EdgeTtsAdapter:
    adapter_id = "edge_tts"

    def __init__(self, voice_id: str = DEFAULT_VOICE) -> None:
        if voice_id in EXCLUDED_FEMALE_VOICES:
            raise ValueError(
                f"Voice '{voice_id}' is excluded for male Alim narration. Use '{DEFAULT_VOICE}'."
            )
        self.voice_id = voice_id

    def synthesize(self, request: VoiceSynthesisRequest) -> VoiceSynthesisResult:
        text = request.text_bn_phonetic.strip()
        if not text:
            raise ValueError("Empty Bangla script text.")
        voice_id = request.voice_id or self.voice_id
        if voice_id in EXCLUDED_FEMALE_VOICES:
            raise ValueError(
                f"Voice '{voice_id}' is excluded for male Alim narration. Use '{DEFAULT_VOICE}'."
            )

        try:
            import edge_tts  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError(
                "edge-tts is not installed. Install with `pip install edge-tts>=7.0.0`."
            ) from exc

        request.output_wav.parent.mkdir(parents=True, exist_ok=True)

        async def _run() -> None:
            communicate = edge_tts.Communicate(text=text, voice=voice_id)
            await communicate.save(str(request.output_wav))

        asyncio.run(_run())
        return VoiceSynthesisResult(
            adapter_id=self.adapter_id,
            output_wav=request.output_wav,
            duration_sec=0.0,
            status="ok",
            model_id="edge-tts",
            voice_id=voice_id,
        )
