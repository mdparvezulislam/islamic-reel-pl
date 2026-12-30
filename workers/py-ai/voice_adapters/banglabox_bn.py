"""Tier 4 (Optional Consent-Only Cloning Plugin): EMTIAZZ/banglabox-bangladeshi-bangla-tts.

LICENSE: MIT (model/repo code). Note: associated speaker corpus dataset is gated /
non-commercial research only.

HARD RULE: Never clone any real Islamic scholar's or speaker's voice without explicit
written consent (`consent_verified=True` is mandatory).
HARD-EXCLUDED: `EMTIAZZ/bangladeshi-bangla-tts-xtts-v2` (non-commercial Coqui license, 5.65 GB)
and `EMTIAZZ/bangladeshi-bangla-tts-vits` (single-speaker FEMALE voice).
"""

from __future__ import annotations

from pathlib import Path

from .base import VoiceSynthesisRequest, VoiceSynthesisResult

MODEL_ID = "EMTIAZZ/banglabox-bangladeshi-bangla-tts"
MODEL_LICENSE = "MIT"
DATASET_WARNING = (
    "Associated BanglaBox speaker corpus dataset is gated/non-commercial research only; "
    "use strictly with explicit written voice-owner consent."
)
HARD_EXCLUDED_MODELS: frozenset[str] = frozenset(
    {
        "EMTIAZZ/bangladeshi-bangla-tts-xtts-v2",
        "EMTIAZZ/bangladeshi-bangla-tts-vits",
    }
)


class BanglaBoxBnAdapter:
    adapter_id = "banglabox_lora"

    def __init__(self, model_id: str = MODEL_ID, consent_verified: bool = False) -> None:
        if model_id in HARD_EXCLUDED_MODELS:
            raise ValueError(
                f"Model '{model_id}' is HARD-EXCLUDED per docs/VERIFIED_MODELS_AND_LICENSES.md."
            )
        if model_id != MODEL_ID:
            raise ValueError(f"Unsupported BanglaBox model '{model_id}'. Expected '{MODEL_ID}'.")
        self.model_id = model_id
        self.license = MODEL_LICENSE
        self.consent_verified = consent_verified

    def check_consent(self, request: VoiceSynthesisRequest) -> None:
        """Enforce mandatory voice-owner consent verification before any cloning operation."""
        if not (self.consent_verified or request.consent_verified):
            raise PermissionError(
                "Consent gate blocked cloning: `consent_verified=True` is MANDATORY for "
                f"{MODEL_ID}. Never clone any speaker or scholar voice without explicit written consent."
            )

    def synthesize(self, request: VoiceSynthesisRequest) -> VoiceSynthesisResult:
        if not request.text_bn_phonetic.strip():
            raise ValueError("Empty Bangla script text.")
        if request.model_id and request.model_id in HARD_EXCLUDED_MODELS:
            raise ValueError(
                f"Model '{request.model_id}' is HARD-EXCLUDED per docs/VERIFIED_MODELS_AND_LICENSES.md."
            )
        self.check_consent(request)

        if request.reference_audio is not None and not Path(request.reference_audio).exists():
            raise FileNotFoundError(f"Consent reference audio not found: {request.reference_audio}")

        try:
            import torch  # type: ignore[import-not-found]  # noqa: F401
        except ImportError as exc:
            raise RuntimeError(
                "Optional offline cloning dependencies (`torch`) are not installed. "
                "Install via Isolated Model Manager before running BanglaBox LoRA inference."
            ) from exc

        raise RuntimeError(
            f"Local weights for '{MODEL_ID}' ({MODEL_LICENSE}) must be installed and SHA-256 "
            "verified through the Isolated Model Manager before synthesis. " + DATASET_WARNING
        )
