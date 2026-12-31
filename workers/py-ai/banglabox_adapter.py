"""Isolated Zero-Shot Local Bangladeshi Bangla Voice Cloning Adapter (BanglaBox).

Model: `EMTIAZZ/banglabox-bangladeshi-bangla-tts` (MIT, public, NOT gated)
  - 0.5% CER on in-domain Bangladeshi Bangla, 0.7% on complex juktakkhor
  - SECS 0.738 zero-shot speaker similarity from a 10–15s reference WAV
  - Runs in its OWN isolated venv (`library/models/banglabox/.venv`) so core studio
    stays ultra-lightweight (`0 MB` idle RAM on Mac Mini M1 8GB!)

Ethical & License Policy:
  - Always obtain explicit consent before cloning any real human speaker's voice.
  - Never use `EMTIAZZ/bangladeshi-bangla-tts-xtts-v2` (non-commercial Coqui license).
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import subprocess

APP_BUNDLE_ID = "com.projuktilabs.islamic-reel-pl"
DATA_DIR = pathlib.Path(
    os.environ.get(
        "ISLAMIC_REEL_DATA_DIR",
        str(pathlib.Path.home() / "Library/Application Support" / APP_BUNDLE_ID),
    )
)
MODEL_DIR = DATA_DIR / "library/models/banglabox"
VENV_DIR = MODEL_DIR / ".venv"
VENV_PY = VENV_DIR / "bin/python"
VOICE_REFS_DIR = DATA_DIR / "vault/voice_refs"
HF_REPO = "EMTIAZZ/banglabox-bangladeshi-bangla-tts"


def status() -> dict:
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
        "ready": has_weights and has_venv and len(refs) > 0,
        "voice_refs": refs,
        "expected_download_gb": 3.2,
    }


def install_plugin() -> dict:
    """Downloads BanglaBox weights via huggingface_hub into isolated venv (on-demand only)."""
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
            "bnnumerizer", "bnunicodenormalizer",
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
    return status()


def synthesize(text: str, out_wav: str, ref_wav: str | None = None) -> dict:
    st = status()
    if not st["weights_installed"] or not st["venv_ready"]:
        raise RuntimeError("BanglaBox plugin not installed yet. Run: banglabox_adapter.py install")
    chosen_ref = pathlib.Path(ref_wav) if ref_wav else None
    if not chosen_ref or not chosen_ref.exists():
        for name in ("custom_ref.wav", "charon_master_ref.wav"):
            p = VOICE_REFS_DIR / name
            if p.exists():
                chosen_ref = p
                break
        if not chosen_ref:
            chosen_ref = MODEL_DIR / "voices/ref_male.wav"
    if not chosen_ref.exists():
        raise FileNotFoundError(f"No reference WAV found (checked {VOICE_REFS_DIR} and {chosen_ref})")

    infer_py = MODEL_DIR / "inference/infer.py"
    if not infer_py.exists():
        raise FileNotFoundError(f"Missing inference script: {infer_py}")

    subprocess.run(
        [
            str(VENV_PY), str(infer_py),
            "--text", text.strip(),
            "--ref", str(chosen_ref),
            "--out", str(out_wav),
        ],
        check=True,
        cwd=str(MODEL_DIR / "inference"),
    )
    return {"ok": True, "out_wav": str(out_wav), "ref_used": chosen_ref.name, "provider": "banglabox-local"}


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    sub.add_parser("install")
    sp = sub.add_parser("synth")
    sp.add_argument("--text", required=True)
    sp.add_argument("--out", required=True)
    sp.add_argument("--ref", default=None)
    args = ap.parse_args()
    if args.cmd == "status":
        out = status()
    elif args.cmd == "install":
        out = install_plugin()
    else:
        out = synthesize(args.text, args.out, args.ref)
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
