from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(slots=True)
class VoiceSynthesisRequest:
    text_bn_phonetic: str
    output_wav: Path
    paragraph_pause_sec: float = 0.65
    chunk_gap_sec: float = 0.28
    pre_lesson_silence_sec: float = 0.4
    style_prompt: str = (
        "Speak in a mature, calm, warm, trustworthy Bangladeshi male Islamic scholar (Alim) tone. "
        "Explain gently and sincerely with natural reflective pauses; never robotic."
    )
    voice_id: str | None = None
    model_id: str | None = None
    language_code: str = "bn-BD"
    voice_seed: int | None = None
    consent_verified: bool = False
    reference_audio: Path | None = None


@dataclass(slots=True)
class VoiceSynthesisResult:
    adapter_id: str
    output_wav: Path
    duration_sec: float
    status: str
    model_id: str | None = None
    voice_id: str | None = None


class VoiceAdapter(Protocol):
    adapter_id: str

    def synthesize(self, request: VoiceSynthesisRequest) -> VoiceSynthesisResult: ...
