"""EXCLUDED adapter: `EMTIAZZ/bangladeshi-bangla-tts-vits`.

Per GEMINI.md and docs/VERIFIED_MODELS_AND_LICENSES.md, this model is a
single-speaker FEMALE voice with research/non-commercial licensing and is
EXCLUDED for male Bangladeshi Alim narration. Use `edge_tts_adapter`
(`bn-BD-PradeepNeural`) for fast free male drafts instead.
"""

from __future__ import annotations

from .base import VoiceSynthesisRequest, VoiceSynthesisResult

EXCLUDED_MODEL_ID = "EMTIAZZ/bangladeshi-bangla-tts-vits"


class BanglaVitsAdapter:
    adapter_id = "bangla_vits"

    def synthesize(self, request: VoiceSynthesisRequest) -> VoiceSynthesisResult:
        raise ValueError(
            f"'{EXCLUDED_MODEL_ID}' is EXCLUDED for male Alim narration "
            "(single-speaker FEMALE voice, non-commercial research). "
            "Use EdgeTtsAdapter ('bn-BD-PradeepNeural') or GeminiTtsAdapter ('gemini-3.8-flash-tts')."
        )
