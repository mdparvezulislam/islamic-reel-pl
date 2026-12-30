"""Bangla Narration Chunking, Lexicon Preprocessing & FFmpeg Audio Mastering.

Implements:
  - Sentence chunker preserving honorific abbreviations (সা., রা., রহ., আ.)
  - Arabic-Bangla Pronunciation Lexicon loader & longest-match pre-processor
  - Voice Profile presets (`alim_deep`, `gentle_nasihat`, `dramatic_reminder`)
  - Two-pass FFmpeg loudnorm command builder (-14.0 LUFS, -1.0 dBTP)
  - Warm low-mid EQ (150 Hz) + gentle compression chain
  - Crossfaded -24 dB halal ambience loop builder (ZERO musical instruments)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DEFAULT_LEXICON_PATH = (
    Path(__file__).resolve().parents[2]
    / "packages"
    / "audio-dictionary"
    / "data"
    / "arabic_bangla_lexicon.json"
)

# Abbreviations that contain '.' and must NOT split a Bangla sentence.
PROTECTED_ABBREVS = ("সা.", "রা.", "রহ.", "আ.", "নং.", "ড.", "মো.")

VOICE_PROFILE_PRESETS: dict[str, dict[str, Any]] = {
    "alim_deep": {
        "schema_version": "1.0.0",
        "profile_id": "alim_deep",
        "display_name": "Alim Deep (Warm Scholar)",
        "provider": "gemini_tts",
        "model_id": "gemini-3.8-flash-tts",
        "voice_id": "Charon",
        "language_code": "bn-BD",
        "style_prompt": (
            "Speak in a mature, deep, calm, trustworthy Bangladeshi male Islamic scholar (Alim) tone. "
            "Deliver Hadith words with reverence and natural reflective pauses; never robotic."
        ),
        "voice_seed": 42,
        "chunk_pause_ms": 280,
        "paragraph_pause_ms": 650,
        "pre_lesson_silence_ms": 400,
        "lexicon_version": "1.0.0",
        "target_lufs": -14.0,
        "true_peak_dbtp": -1.0,
        "eq_freq_hz": 150,
        "eq_gain_db": 2.0,
        "ambience_track_id": "soft_desert_breeze_halal",
        "ambience_gain_db": -24.0,
        "ambience_crossfade_sec": 2.0,
        "consent_verified": False,
    },
    "gentle_nasihat": {
        "schema_version": "1.0.0",
        "profile_id": "gentle_nasihat",
        "display_name": "Gentle Nasihat (Heartfelt)",
        "provider": "gemini_tts",
        "model_id": "gemini-3.8-flash-tts",
        "voice_id": "Puck",
        "language_code": "bn-BD",
        "style_prompt": (
            "Speak softly and warmly like a caring Bangladeshi teacher offering gentle nasihat. "
            "Clear Bangla articulation, comforting pace, unhurried pauses between reflections."
        ),
        "voice_seed": 108,
        "chunk_pause_ms": 340,
        "paragraph_pause_ms": 750,
        "pre_lesson_silence_ms": 400,
        "lexicon_version": "1.0.0",
        "target_lufs": -14.0,
        "true_peak_dbtp": -1.0,
        "eq_freq_hz": 150,
        "eq_gain_db": 1.5,
        "ambience_track_id": "subtle_rain_ambience_halal",
        "ambience_gain_db": -24.0,
        "ambience_crossfade_sec": 2.5,
        "consent_verified": False,
    },
    "dramatic_reminder": {
        "schema_version": "1.0.0",
        "profile_id": "dramatic_reminder",
        "display_name": "Dramatic Reminder (Grave & Focused)",
        "provider": "gemini_tts",
        "model_id": "gemini-3.8-flash-tts",
        "voice_id": "Fenrir",
        "language_code": "bn-BD",
        "style_prompt": (
            "Speak in a serious, dignified, emotionally resonant Bangladeshi male scholar tone. "
            "Measured cadence, crisp diction, solemn weight before the core life lesson."
        ),
        "voice_seed": 777,
        "chunk_pause_ms": 380,
        "paragraph_pause_ms": 850,
        "pre_lesson_silence_ms": 400,
        "lexicon_version": "1.0.0",
        "target_lufs": -14.0,
        "true_peak_dbtp": -1.0,
        "eq_freq_hz": 150,
        "eq_gain_db": 2.5,
        "ambience_track_id": "quiet_night_wind_halal",
        "ambience_gain_db": -24.0,
        "ambience_crossfade_sec": 2.0,
        "consent_verified": False,
    },
}


def get_voice_profile(profile_id: str) -> dict[str, Any]:
    """Return a copy of a built-in voice profile preset."""
    if profile_id not in VOICE_PROFILE_PRESETS:
        raise ValueError(
            f"Unknown voice profile '{profile_id}'. Available: {', '.join(VOICE_PROFILE_PRESETS)}"
        )
    return dict(VOICE_PROFILE_PRESETS[profile_id])


def load_lexicon(path: Path | None = None) -> dict[str, Any]:
    """Load Arabic-Bangla phonetic pronunciation lexicon JSON."""
    lex_path = path or DEFAULT_LEXICON_PATH
    if not lex_path.exists():
        raise FileNotFoundError(f"Lexicon file not found: {lex_path}")
    return json.loads(lex_path.read_text(encoding="utf-8"))


def apply_lexicon(text: str, lexicon: dict[str, Any] | None = None) -> tuple[str, list[dict[str, Any]]]:
    """Apply Arabic-Bangla pronunciation substitutions longest-match first.

    Returns `(processed_text, applied_entries)`.
    """
    lex = lexicon if lexicon is not None else load_lexicon()
    entries = sorted(lex.get("entries", []), key=lambda e: len(e.get("source", "")), reverse=True)
    processed = text
    applied: list[dict[str, Any]] = []

    for entry in entries:
        src = entry.get("source", "")
        spoken = entry.get("spoken_bn", "")
        if not src or not spoken:
            continue
        if src in processed:
            count = processed.count(src)
            processed = processed.replace(src, spoken)
            applied.append(
                {
                    "source": src,
                    "spoken_bn": spoken,
                    "category": entry.get("category", "general"),
                    "pause_after_ms": int(entry.get("pause_after_ms", 0)),
                    "count": count,
                }
            )
    return processed, applied


def chunk_bangla_script(text: str, max_chars: int = 240) -> list[str]:
    """Split Bangla narration into TTS-friendly sentence chunks while preserving honorifics."""
    if not text or not text.strip():
        return []

    sentinel_map: dict[str, str] = {}
    working = text.strip()
    for idx, abbrev in enumerate(PROTECTED_ABBREVS):
        token = f"__ABBR_{idx}__"
        if abbrev in working:
            sentinel_map[token] = abbrev
            working = working.replace(abbrev, token)

    raw_sentences = re.split(r"(?<=[।?!؟])\s+|\n{2,}|\n", working)
    restored: list[str] = []
    for sent in raw_sentences:
        s = sent.strip()
        if not s:
            continue
        for token, abbrev in sentinel_map.items():
            s = s.replace(token, abbrev)
        restored.append(s)

    chunks: list[str] = []
    buffer = ""
    for sent in restored:
        if not buffer:
            buffer = sent
        elif len(buffer) + 1 + len(sent) <= max_chars:
            buffer = f"{buffer} {sent}"
        else:
            chunks.append(buffer)
            buffer = sent
    if buffer:
        chunks.append(buffer)
    return chunks


def build_mastering_filter_chain(
    target_lufs: float = -14.0,
    true_peak_dbtp: float = -1.0,
    lra: float = 11.0,
    eq_freq_hz: int = 150,
    eq_gain_db: float = 2.0,
    measured_stats: dict[str, float] | None = None,
) -> str:
    """Build warm low-mid EQ + gentle compression + loudnorm FFmpeg audio filter string."""
    eq_filter = f"equalizer=f={eq_freq_hz}:t=q:w=1.2:g={eq_gain_db:.1f}"
    comp_filter = "acompressor=threshold=-20dB:ratio=2.5:attack=15:release=180:makeup=1.5dB"
    if measured_stats is None:
        loudnorm = (
            f"loudnorm=I={target_lufs:.1f}:TP={true_peak_dbtp:.1f}:LRA={lra:.1f}:print_format=json"
        )
    else:
        loudnorm = (
            f"loudnorm=I={target_lufs:.1f}:TP={true_peak_dbtp:.1f}:LRA={lra:.1f}"
            f":measured_I={measured_stats['input_i']}"
            f":measured_TP={measured_stats['input_tp']}"
            f":measured_LRA={measured_stats['input_lra']}"
            f":measured_thresh={measured_stats['input_thresh']}"
            f":offset={measured_stats['target_offset']}"
            ":linear=true:print_format=summary"
        )
    return f"{eq_filter},{comp_filter},{loudnorm}"


def build_loudnorm_pass1_cmd(
    input_wav: Path,
    target_lufs: float = -14.0,
    true_peak_dbtp: float = -1.0,
    lra: float = 11.0,
    eq_freq_hz: int = 150,
    eq_gain_db: float = 2.0,
) -> list[str]:
    """Build FFmpeg pass-1 analysis command for two-pass loudnorm (-14.0 LUFS / -1.0 dBTP)."""
    af = build_mastering_filter_chain(
        target_lufs=target_lufs,
        true_peak_dbtp=true_peak_dbtp,
        lra=lra,
        eq_freq_hz=eq_freq_hz,
        eq_gain_db=eq_gain_db,
        measured_stats=None,
    )
    return ["ffmpeg", "-hide_banner", "-i", str(input_wav), "-af", af, "-f", "null", "-"]


def parse_loudnorm_stats(stderr_text: str) -> dict[str, float]:
    """Parse JSON measurement block printed by FFmpeg loudnorm pass 1."""
    match = re.search(r"\{\s*\"input_i\"[\s\S]*?\}", stderr_text)
    if not match:
        raise ValueError("Could not find FFmpeg loudnorm JSON block in stderr output.")
    raw = json.loads(match.group(0))
    return {
        "input_i": float(raw["input_i"]),
        "input_tp": float(raw["input_tp"]),
        "input_lra": float(raw["input_lra"]),
        "input_thresh": float(raw["input_thresh"]),
        "target_offset": float(raw["target_offset"]),
    }


def build_loudnorm_pass2_cmd(
    input_wav: Path,
    output_wav: Path,
    measured_stats: dict[str, float],
    target_lufs: float = -14.0,
    true_peak_dbtp: float = -1.0,
    lra: float = 11.0,
    eq_freq_hz: int = 150,
    eq_gain_db: float = 2.0,
    sample_rate: int = 48000,
) -> list[str]:
    """Build FFmpeg pass-2 mastering command outputting 48 kHz WAV at -14.0 LUFS / -1.0 dBTP."""
    af = build_mastering_filter_chain(
        target_lufs=target_lufs,
        true_peak_dbtp=true_peak_dbtp,
        lra=lra,
        eq_freq_hz=eq_freq_hz,
        eq_gain_db=eq_gain_db,
        measured_stats=measured_stats,
    )
    return [
        "ffmpeg",
        "-hide_banner",
        "-y",
        "-i",
        str(input_wav),
        "-af",
        af,
        "-ar",
        str(sample_rate),
        "-c:a",
        "pcm_s16le",
        str(output_wav),
    ]


def build_ambience_mix_cmd(
    voice_wav: Path,
    ambience_wav: Path,
    output_wav: Path,
    ambience_gain_db: float = -24.0,
    crossfade_sec: float = 2.0,
    sample_rate: int = 48000,
) -> list[str]:
    """Build FFmpeg command mixing a crossfaded halal ambience loop (-24 dB default, ZERO music).

    Schema guard: `ambience_gain_db` MUST be <= -18.0 dB so narration remains crystal clear.
    """
    if ambience_gain_db > -18.0:
        raise ValueError(
            f"ambience_gain_db must be <= -18.0 dB (got {ambience_gain_db} dB) to protect narration clarity."
        )
    if not (0.5 <= crossfade_sec <= 5.0):
        raise ValueError("crossfade_sec must be between 0.5 and 5.0 seconds.")

    filter_complex = (
        f"[1:a]aresample={sample_rate},aloop=loop=-1:size=2e+09,"
        f"afade=t=in:st=0:d={crossfade_sec:.2f},"
        f"volume={ambience_gain_db:.1f}dB[amb];"
        f"[0:a]aresample={sample_rate}[vox];"
        "[vox][amb]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[out]"
    )
    return [
        "ffmpeg",
        "-hide_banner",
        "-y",
        "-i",
        str(voice_wav),
        "-i",
        str(ambience_wav),
        "-filter_complex",
        filter_complex,
        "-map",
        "[out]",
        "-ar",
        str(sample_rate),
        "-c:a",
        "pcm_s16le",
        str(output_wav),
    ]


def build_insert_silence_cmd(
    input_wav: Path,
    output_wav: Path,
    insert_at_ms: int,
    silence_ms: int = 400,
    sample_rate: int = 48000,
) -> list[str]:
    """Insert an exact post-alignment silence gap (default 400 ms) into narration WAV."""
    if insert_at_ms < 0 or silence_ms <= 0:
        raise ValueError("insert_at_ms must be >= 0 and silence_ms must be > 0.")
    split_sec = insert_at_ms / 1000.0
    dur_sec = silence_ms / 1000.0
    filter_complex = (
        f"[0:a]atrim=start=0:end={split_sec:.3f},asetpts=PTS-STARTPTS[pre];"
        f"anullsrc=r={sample_rate}:cl=mono:d={dur_sec:.3f}[gap];"
        f"[0:a]atrim=start={split_sec:.3f},asetpts=PTS-STARTPTS[post];"
        "[pre][gap][post]concat=n=3:v=0:a=1[out]"
    )
    return [
        "ffmpeg",
        "-hide_banner",
        "-y",
        "-i",
        str(input_wav),
        "-filter_complex",
        filter_complex,
        "-map",
        "[out]",
        "-ar",
        str(sample_rate),
        "-c:a",
        "pcm_s16le",
        str(output_wav),
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare Bangla TTS chunks & FFmpeg mastering commands.")
    parser.add_argument("--text", required=True, help="Bangla narration text.")
    parser.add_argument("--profile", default="alim_deep", choices=list(VOICE_PROFILE_PRESETS.keys()))
    parser.add_argument("--lexicon", type=Path, default=DEFAULT_LEXICON_PATH)
    parser.add_argument("--input-wav", type=Path, default=Path("raw_narration.wav"))
    parser.add_argument("--output-wav", type=Path, default=Path("mastered_narration.wav"))
    args = parser.parse_args()

    lex = load_lexicon(args.lexicon)
    spoken, applied = apply_lexicon(args.text, lex)
    chunks = chunk_bangla_script(spoken)
    profile = get_voice_profile(args.profile)

    payload = {
        "profile": profile,
        "lexicon_version": lex.get("version", "unknown"),
        "applied_lexicon_entries": applied,
        "chunks": chunks,
        "ffmpeg_pass1_cmd": build_loudnorm_pass1_cmd(
            args.input_wav,
            target_lufs=profile["target_lufs"],
            true_peak_dbtp=profile["true_peak_dbtp"],
            eq_freq_hz=profile["eq_freq_hz"],
            eq_gain_db=profile["eq_gain_db"],
        ),
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
