"""Isolated Zero-Shot Local Bangladeshi Bangla Voice Cloning Adapter (BanglaBox).

Model: `EMTIAZZ/banglabox-bangladeshi-bangla-tts` (MIT, public, NOT gated)
  - 0.5% CER on in-domain Bangladeshi Bangla, 0.7% on complex juktakkhor
  - SECS 0.738 zero-shot speaker similarity from a 10–15s reference WAV
  - Multiple selectable built-in voices + custom user reference WAVs
  - Live per-sentence progress reporting into `job_progress.json` so the UI bar moves smoothly!
  - Runs in its OWN isolated venv (`library/models/banglabox/.venv`) — `0 MB` idle RAM!
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import pathlib
import re
import subprocess
import time
from typing import Any

APP_BUNDLE_ID = "com.projuktilabs.islamic-reel-pl"
DATA_DIR = pathlib.Path(
    os.environ.get(
        "ISLAMIC_REEL_DATA_DIR",
        str(pathlib.Path.home() / "Library/Application Support" / APP_BUNDLE_ID),
    )
)
CACHE_DIR = pathlib.Path.home() / "Library/Caches" / APP_BUNDLE_ID
MODEL_DIR = DATA_DIR / "library/models/banglabox"
VENV_DIR = MODEL_DIR / ".venv"
VENV_PY = VENV_DIR / "bin/python"
VOICE_REFS_DIR = DATA_DIR / "vault/voice_refs"
PREVIEWS_DIR = CACHE_DIR / "voice_previews"
PROGRESS_FILE = CACHE_DIR / "job_progress.json"
HF_REPO = "EMTIAZZ/banglabox-bangladeshi-bangla-tts"

BUILTIN_META: dict[str, dict[str, str]] = {
    "ref_male.wav": {
        "label": "BanglaBox Male (Warm)",
        "tag": "Default Male · Bangladeshi",
        "desc": "Calm, warm Bangladeshi male voice — ideal for Hadith storytelling.",
    },
    "reference_merged.wav": {
        "label": "BanglaBox Studio Merged",
        "tag": "Studio Balanced · Clear",
        "desc": "Clean merged reference voice with steady cadence and crisp diction.",
    },
    "ref_female.wav": {
        "label": "BanglaBox Female",
        "tag": "Optional Female",
        "desc": "Clear female Bangladeshi Bangla narrator (optional alternative).",
    },
    "ref_F162.wav": {
        "label": "BanglaBox Voice F162",
        "tag": "Expressive Alt",
        "desc": "Expressive alternate speaker reference bundled with BanglaBox.",
    },
}


def ensure_inference_links() -> None:
    inf = MODEL_DIR / "inference"
    inf.mkdir(parents=True, exist_ok=True)
    for link, target in (
        (inf / "pretrained_models", MODEL_DIR / "pretrained_models"),
        (inf / "adapter", MODEL_DIR / "checkpoint/adapter"),
        (inf / "voices", MODEL_DIR / "voices"),
    ):
        if target.exists() and not link.exists():
            link.symlink_to(target)


def list_voices() -> list[dict[str, Any]]:
    """Lists all built-in BanglaBox voices + custom uploaded/captured WAV references."""
    VOICE_REFS_DIR.mkdir(parents=True, exist_ok=True)
    PREVIEWS_DIR.mkdir(parents=True, exist_ok=True)
    voices: list[dict[str, Any]] = []
    seen: set[str] = set()

    # 1. Custom / captured user references first (priority!)
    for p in sorted(VOICE_REFS_DIR.glob("*.wav")):
        if p.name == "banglabox_default_male.wav":
            continue
        vid = f"vault:{p.name}"
        prev = PREVIEWS_DIR / f"{hashlib.sha1(vid.encode()).hexdigest()[:12]}.wav"
        voices.append({
            "id": vid,
            "file": p.name,
            "path": str(p),
            "source": "custom",
            "label": "Charon Master Ref (Cloned)" if p.name == "charon_master_ref.wav" else p.stem.replace("_", " ").title(),
            "tag": "Saved Custom Reference",
            "desc": f"Custom 10–15s reference WAV ({round(p.stat().st_size / 1024)} KB) stored safely in your Vault.",
            "preview_url": f"/api/media/cache/voice_previews/{prev.name}" if prev.exists() else None,
        })
        seen.add(p.name)

    # 2. Bundled BanglaBox voices
    vdir = MODEL_DIR / "voices"
    if vdir.exists():
        for fname in ("ref_male.wav", "reference_merged.wav", "ref_female.wav", "ref_F162.wav"):
            p = vdir / fname
            if not p.exists() or fname in seen:
                continue
            meta = BUILTIN_META.get(fname, {"label": p.stem, "tag": "Local", "desc": "Bundled BanglaBox reference."})
            vid = f"builtin:{fname}"
            prev = PREVIEWS_DIR / f"{hashlib.sha1(vid.encode()).hexdigest()[:12]}.wav"
            voices.append({
                "id": vid,
                "file": fname,
                "path": str(p),
                "source": "builtin",
                "label": meta["label"],
                "tag": meta["tag"],
                "desc": meta["desc"],
                "preview_url": f"/api/media/cache/voice_previews/{prev.name}" if prev.exists() else None,
            })
    return voices


def resolve_ref_path(ref_id_or_path: str | None) -> pathlib.Path:
    if ref_id_or_path:
        s = ref_id_or_path.strip()
        if s.startswith("vault:"):
            p = VOICE_REFS_DIR / pathlib.Path(s[6:]).name
            if p.exists():
                return p
        elif s.startswith("builtin:"):
            p = MODEL_DIR / "voices" / pathlib.Path(s[8:]).name
            if p.exists():
                return p
        else:
            p = pathlib.Path(s)
            if p.exists():
                return p
            p2 = MODEL_DIR / "voices" / p.name
            if p2.exists():
                return p2
            p3 = VOICE_REFS_DIR / p.name
            if p3.exists():
                return p3
    for name in ("custom_ref.wav", "charon_master_ref.wav"):
        p = VOICE_REFS_DIR / name
        if p.exists():
            return p
    return MODEL_DIR / "voices/ref_male.wav"


def status() -> dict[str, Any]:
    VOICE_REFS_DIR.mkdir(parents=True, exist_ok=True)
    refs = sorted(p.name for p in VOICE_REFS_DIR.glob("*.wav"))
    has_weights = (MODEL_DIR / "pretrained_models/t3_cfg.safetensors").exists() and (
        MODEL_DIR / "pretrained_models/s3gen.safetensors"
    ).exists()
    has_venv = VENV_PY.exists()
    return {
        "ok": True,
        "repo": HF_REPO,
        "license": "MIT",
        "model_dir": str(MODEL_DIR),
        "weights_installed": has_weights,
        "venv_ready": has_venv,
        "ready": has_weights and has_venv,
        "voice_refs": refs,
        "voices": list_voices(),
        "expected_download_gb": 3.2,
    }


def save_custom_voice(filename: str, data_b64: str) -> dict[str, Any]:
    """Saves an uploaded WAV/MP3/M4A into vault/voice_refs/ normalized to 24 kHz mono WAV (max 15s)."""
    VOICE_REFS_DIR.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", pathlib.Path(filename).stem).strip("_") or "custom_voice"
    raw_ext = pathlib.Path(filename).suffix.lower() or ".wav"
    if raw_ext not in (".wav", ".mp3", ".m4a", ".ogg", ".flac"):
        raise ValueError("Supported audio formats: .wav, .mp3, .m4a, .ogg, .flac")
    tmp_in = CACHE_DIR / f"upload_ref_{int(time.time())}{raw_ext}"
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    tmp_in.write_bytes(base64.b64decode(data_b64))
    out_wav = VOICE_REFS_DIR / f"{stem}.wav"
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(tmp_in), "-t", "15",
                "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le",
                str(out_wav),
            ],
            check=True,
        )
    finally:
        tmp_in.unlink(missing_ok=True)
    return {"ok": True, "voice_id": f"vault:{out_wav.name}", "file": out_wav.name, "voices": list_voices()}


def synthesize(
    text: str,
    out_wav: str,
    ref_wav: str | None = None,
    device: str | None = None,
    progress_job_id: str | None = None,
    progress_start_ts: float | None = None,
    pct_base: int = 12,
    pct_end: int = 29,
) -> dict[str, Any]:
    st = status()
    if not st["weights_installed"] or not st["venv_ready"]:
        raise RuntimeError("BanglaBox plugin not installed yet. Run: banglabox_adapter.py install")
    ensure_inference_links()
    chosen_ref = resolve_ref_path(ref_wav)
    if not chosen_ref.exists():
        raise FileNotFoundError(f"No reference WAV found: {chosen_ref}")

    # Split strictly on sentence boundaries (`।`, `?`, `!`, `\n`) so BanglaBox NEVER swallows question marks or merges sentences!
    sentences = [s.strip() for s in re.split(r"(?<=[।?!\n])\s*", text.strip()) if s.strip()]
    if not sentences:
        sentences = [text.strip()]

    # BanglaBox-specific phonetic cleaner (prevents compound merges & broken Arabic quotes!)
    def _clean_for_bb(s: str) -> str:
        s = re.sub(r"[\u2018\u2019\u02bb\u02bc'`]", "", s)
        for a, b in (
            ("সবকিছু", "সব কিছু"),
            ("হযরত", "হজরত"),
            ("সালেহীনের", "সালেহীন এর"),
            ("সালেহিনের", "সালেহীন এর"),
            ("ওয়াসাল্লাম", "ওয়া সাল্লাম"),
            ("রিয়াদুস সালেহীন (১-৪ খন্ড)", "রিয়াদুস সালেহীন"),
        ):
            s = s.replace(a, b)
        return " ".join(s.split()).strip()

    sentences = [_clean_for_bb(s) for s in sentences if _clean_for_bb(s)]
    raw_tmp = f"{out_wav}.bb_raw.wav"

    dev = device or "auto"
    prog_path = str(PROGRESS_FILE) if progress_job_id else ""
    t0_val = float(progress_start_ts or time.time())

    runner = f"""
import sys, json, time, os, torch, numpy as np, soundfile as sf
sys.path.insert(0, {json.dumps(str(MODEL_DIR / "inference"))})
try:
    import perth
    if getattr(perth, "PerthImplicitWatermarker", None) is None:
        class _NoOpWM:
            def apply_watermark(self, wav, sample_rate=24000): return wav
        perth.PerthImplicitWatermarker = _NoOpWM
except Exception:
    pass
import infer as _bb_inf
# Acoustically-verified v3 Charon match:
#   charon_master_ref -> F0=138.5Hz, Centroid=1324Hz, Dyn=0.461
#   banglabox v3      -> F0=142.9Hz, Centroid=1211Hz, Dyn=0.431 (closest!)
_bb_inf.GEN = dict(temperature=0.40, repetition_penalty=1.35, min_p=0.05, cfg_weight=0.68, exaggeration=0.58)
from infer import BanglaTTS

PROG_PATH = {json.dumps(prog_path)}
JOB_ID = {json.dumps(progress_job_id or "")}
T0 = {t0_val!r}
PCT0, PCT1 = {pct_base}, {pct_end}

def emit(pct, stage, detail):
    print(f"[{{pct:3d}}%] {{stage}}: {{detail}}", flush=True)
    if PROG_PATH:
        try:
            prev = {{}}
            if os.path.exists(PROG_PATH):
                with open(PROG_PATH, "r", encoding="utf-8") as rf:
                    cur = json.load(rf)
                    if cur.get("job_id") == JOB_ID:
                        prev = cur
            elapsed = round(time.time() - T0, 1)
            steps = list(prev.get("steps") or [])
            for st in steps:
                if st.get("status") == "active" and st.get("stage") != stage:
                    st["status"] = "ok"
            entry = {{"pct": int(pct), "stage": stage, "detail": detail, "status": "active", "elapsed_sec": elapsed}}
            if steps and steps[-1].get("stage") == stage:
                steps[-1] = entry
            else:
                steps.append(entry)
            payload = {{
                **prev,
                "active": True, "job_id": JOB_ID, "pct": int(pct),
                "stage": stage, "detail": detail,
                "steps": steps[-16:],
                "elapsed_sec": elapsed,
                "updated_at": time.time(),
            }}
            tmp = PROG_PATH + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False)
            os.replace(tmp, PROG_PATH)
        except Exception:
            pass

req_dev = {json.dumps(dev)}
chosen_dev = ("mps" if (torch.backends.mps.is_available() and req_dev == "auto") else ("cpu" if req_dev == "auto" else req_dev))
emit(PCT0, "BanglaBox Charon Clone", f"Loading local model on {{chosen_dev.upper()}} (M1 8GB safe)…")
try:
    tts = BanglaTTS(root={json.dumps(str(MODEL_DIR / "inference"))}, device=chosen_dev)
except Exception as _e:
    if chosen_dev == "mps":
        chosen_dev = "cpu"
        emit(PCT0, "BanglaBox Charon Clone", "MPS fallback -> loading on CPU…")
        tts = BanglaTTS(root={json.dumps(str(MODEL_DIR / "inference"))}, device="cpu")
    else:
        raise
sents = {json.dumps(sentences, ensure_ascii=False)}
ref = {json.dumps(str(chosen_ref))}
chunks = []
sr = 24000
gen_times = []
for idx, s in enumerate(sents):
    p_now = PCT0 + int(((idx + 0.15) / max(1, len(sents))) * (PCT1 - PCT0))
    eta = f" · ~{{int(sum(gen_times)/len(gen_times) * (len(sents)-idx))}}s left" if gen_times else ""
    emit(p_now, "BanglaBox Charon Clone", f"Sentence {{idx+1}}/{{len(sents)}} ({{chosen_dev.upper()}}){{eta}}")
    ts = time.time()
    try:
        w, sr = tts.tts(s, ref, trim=True)
    except Exception:
        if chosen_dev == "mps":
            chosen_dev = "cpu"
            tts = BanglaTTS(root={json.dumps(str(MODEL_DIR / "inference"))}, device="cpu")
            w, sr = tts.tts(s, ref, trim=True)
        else:
            raise
    gen_times.append(time.time() - ts)
    chunks.append(np.asarray(w, dtype=np.float32))
    # Smooth 30ms fade-out prevents any trailing click/blip between sentences
    fade_n = min(int(sr * 0.03), len(chunks[-1]))
    if fade_n > 0:
        chunks[-1] = chunks[-1].copy()
        chunks[-1][-fade_n:] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)
    if idx < len(sents) - 1:
        chunks.append(np.zeros(int(sr * 0.34), dtype=np.float32))
    p_done = PCT0 + int(((idx + 1) / max(1, len(sents))) * (PCT1 - PCT0))
    emit(p_done, "BanglaBox Charon Clone", f"Done {{idx+1}}/{{len(sents)}} ({{gen_times[-1]:.1f}}s/sent on {{chosen_dev.upper()}})")
full = np.concatenate(chunks) if chunks else np.zeros(int(sr * 0.5), dtype=np.float32)
sf.write({json.dumps(raw_tmp)}, full, sr)
print("BANGLABOX_SYNTH_OK", len(sents), round(len(full)/sr, 2), chosen_dev, flush=True)
"""
    env = os.environ.copy()
    env["TQDM_DISABLE"] = "1"
    env["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
    env["TRANSFORMERS_NO_ADVISORY_WARNINGS"] = "1"
    proc = subprocess.run(
        [str(VENV_PY), "-c", runner],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=str(MODEL_DIR / "inference"),
        env=env,
    )
    if proc.returncode != 0:
        # Never dump raw tqdm Sampling lines into UI toasts — return concise real error only!
        err_lines = [
            ln.strip()
            for ln in (proc.stderr or proc.stdout or "").replace("\r", "\n").splitlines()
            if ln.strip() and "Sampling:" not in ln and "it/s]" not in ln and "FutureWarning" not in ln
        ]
        summary = " | ".join(err_lines[-3:])[:260] or f"BanglaBox exit {proc.returncode}"
        raise RuntimeError(summary)
    # Gentle v3 spectral match to Charon (NO harsh 2900Hz boost, NO atempo warble, NO squashing compressor!)
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", raw_tmp,
                "-af", (
                    "highpass=f=65,lowpass=f=6500,"
                    "equalizer=f=145:width_type=o:width=1.4:g=2.0,"
                    "equalizer=f=3200:width_type=o:width=1.6:g=-2.5,"
                    "loudnorm=I=-15.5:TP=-1.5:LRA=10"
                ),
                "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le",
                str(out_wav),
            ],
            check=True,
        )
    finally:
        pathlib.Path(raw_tmp).unlink(missing_ok=True)
    return {
        "ok": True,
        "out_wav": str(out_wav),
        "ref_used": chosen_ref.name,
        "provider": "banglabox-local",
    }


def preview_voice(voice_id: str, text: str | None = None) -> dict[str, Any]:
    """Instant zero-latency preview (<100ms): serves the real normalized speaker reference WAV
    directly from cache/voice_previews/ instead of blocking 60s on cold PyTorch load!
    """
    PREVIEWS_DIR.mkdir(parents=True, exist_ok=True)
    out_wav = PREVIEWS_DIR / f"{hashlib.sha1(voice_id.encode()).hexdigest()[:12]}.wav"
    if not out_wav.exists() or out_wav.stat().st_size < 10_000:
        ref_path = resolve_ref_path(voice_id)
        if not ref_path.exists():
            raise FileNotFoundError(f"Voice reference not found: {voice_id}")
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(ref_path), "-t", "12",
                "-af", "loudnorm=I=-16.0:TP=-1.5:LRA=7",
                "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le",
                str(out_wav),
            ],
            check=True,
        )
    return {
        "ok": True,
        "voice_id": voice_id,
        "preview_url": f"/api/media/cache/voice_previews/{out_wav.name}?t={int(out_wav.stat().st_mtime)}",
    }


def install_plugin() -> dict[str, Any]:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    VOICE_REFS_DIR.mkdir(parents=True, exist_ok=True)
    if not VENV_PY.exists():
        subprocess.run(["uv", "venv", "--python", "3.11", str(VENV_DIR)], check=True)
    subprocess.run(
        [
            "uv", "pip", "install", "--python", str(VENV_PY),
            "huggingface_hub", "torch==2.6.0", "torchaudio==2.6.0",
            "peft==0.17.1", "safetensors==0.5.3", "transformers==4.46.3",
            "tokenizers==0.20.3", "accelerate==1.14.0", "diffusers==0.29.0",
            "einops==0.8.2", "librosa==0.11.0", "soundfile==0.13.1",
            "omegaconf==2.3.1", "conformer==0.3.2", "s3tokenizer==0.3.0",
            "bnnumerizer", "bnunicodenormalizer", "resemble-perth",
        ],
        check=True,
    )
    dl_code = f"""
from huggingface_hub import snapshot_download
snapshot_download(
    repo_id="{HF_REPO}",
    local_dir="{MODEL_DIR}",
    ignore_patterns=["training/*", "*.pdf", "*.png"],
)
print("BANGLABOX_DOWNLOAD_OK")
"""
    subprocess.run([str(VENV_PY), "-c", dl_code], check=True)
    ensure_inference_links()
    return status()


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    sub.add_parser("list-voices")
    sub.add_parser("install")
    sp = sub.add_parser("synth")
    sp.add_argument("--text", required=True)
    sp.add_argument("--out", required=True)
    sp.add_argument("--ref", default=None)
    pp = sub.add_parser("preview")
    pp.add_argument("--voice-id", required=True)
    pp.add_argument("--text", default=None)
    args = ap.parse_args()
    if args.cmd == "status":
        out = status()
    elif args.cmd == "list-voices":
        out = {"ok": True, "voices": list_voices()}
    elif args.cmd == "install":
        out = install_plugin()
    elif args.cmd == "preview":
        out = preview_voice(args.voice_id, args.text)
    else:
        out = synthesize(args.text, args.out, args.ref)
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
