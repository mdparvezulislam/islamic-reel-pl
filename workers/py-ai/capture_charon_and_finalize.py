"""Captures the clean 12.5s Gemini `Charon` master voice reference the moment quota resets,
generates a side-by-side `BanglaBox` clone sample, renders `job_riyadus--১০` in 100% pure
Gemini `Charon` + 3D Dynamic Lyric Captions, and sends everything to Telegram!
"""

from __future__ import annotations

import base64
import json
import os
import pathlib
import subprocess
import sys
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import banglabox_adapter
import build_synced_audio as bsa
import render_cinema_film
import studio_ops
import telegram_bridge

DATA_DIR = bsa.DATA_DIR
CACHE_DIR = bsa.CACHE_DIR
VOICE_REFS_DIR = DATA_DIR / "vault/voice_refs"
MASTER_REF = VOICE_REFS_DIR / "charon_master_ref.wav"

REF_TEXT = (
    "আসসালামু আলাইকুম। আজ আমরা সহজ বাংলায় একটি সুন্দর ও দরকারি হাদিস জানব। "
    "প্রতিটি ভালো কাজের আসল দাম নির্ভর করে আমাদের মনের খাঁটি নিয়তের ওপর। "
    "আল্লাহ আমাদের সবাইকে বুঝে আমল করার তৌফিক দিন।"
)


def main() -> None:
    bsa.load_env_local()
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("GEMINI_API_KEY missing")

    VOICE_REFS_DIR.mkdir(parents=True, exist_ok=True)
    from google import genai

    client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
    used_model = ""
    raw_wav = CACHE_DIR / "charon_raw_capture.wav"
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    for m in ("gemini-3.8-flash-lite-tts", "gemini-3.8-flash-tts"):
        try:
            resp = client.models.generate_content(
                model=m,
                contents=REF_TEXT,
                config={
                    "response_modalities": ["AUDIO"],
                    "speech_config": {"voice_config": {"prebuilt_voice_config": {"voice_name": "Charon"}}},
                },
            )
            part = resp.candidates[0].content.parts[0]
            mime = (part.inline_data.mime_type or "").lower()
            raw = part.inline_data.data
            data = raw if isinstance(raw, (bytes, bytearray)) else base64.b64decode(raw)
            if "pcm" in mime or "l16" in mime:
                pcm = raw_wav.with_suffix(".pcm")
                pcm.write_bytes(bytes(data))
                subprocess.run(
                    ["ffmpeg", "-y", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", str(pcm), str(raw_wav)],
                    check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
                pcm.unlink(missing_ok=True)
            else:
                raw_wav.write_bytes(bytes(data))
            used_model = m
            break
        except Exception as exc:
            print(f"[capture] {m} failed: {str(exc)[:180]}", flush=True)

    if not used_model or not raw_wav.exists():
        raise SystemExit("Gemini TTS still in cooldown — retry later.")

    # Save crisp normalized 24 kHz mono master reference!
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(raw_wav), "-t", "14",
            "-af", "silenceremove=start_periods=1:start_silence=0.05:start_threshold=-42dB,loudnorm=I=-16.0:TP=-1.5:LRA=7",
            "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le",
            str(MASTER_REF),
        ],
        check=True,
    )
    raw_wav.unlink(missing_ok=True)

    # Pre-warm instant Voice Studio preview for charon_master_ref.wav
    banglabox_adapter.preview_voice("vault:charon_master_ref.wav")

    # Persist as preferred local cloned voice in SQLite!
    conn = studio_ops.connect_db()
    row = conn.execute("SELECT config_json FROM voice_profiles WHERE profile_id='default' LIMIT 1").fetchone()
    cfg = json.loads(row[0]) if row and row[0] else {"schema_version": "1.0.0", "profile_id": "default"}
    cfg["engine_preference"] = "auto"
    cfg["local_voice_id"] = "vault:charon_master_ref.wav"
    cfg["voice_id"] = "Charon"
    cfg["model_id"] = used_model
    conn.execute(
        "UPDATE voice_profiles SET config_json=? WHERE profile_id='default'",
        (json.dumps(cfg, ensure_ascii=False),),
    )
    conn.commit()
    conn.close()

    # Send original Charon master ref to Telegram
    tok = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    cid = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if tok and cid:
        subprocess.run([
            "curl", "-sS", "--http1.1",
            "-F", f"chat_id={cid}",
            "-F", f"title=1) Original Gemini Charon ({used_model})",
            "-F", "caption=✅ আপনার পছন্দের আসল Gemini Charon ভয়েস ক্যাপচার সম্পন্ন! এটিই এখন Master Ref (charon_master_ref.wav) হিসেবে সেভ করা হয়েছে।",
            "-F", f"audio=@{MASTER_REF};type=audio/wav",
            f"https://api.telegram.org/bot{tok}/sendAudio",
        ], check=False)

    # Generate BanglaBox CLONED comparison clip using charon_master_ref.wav!
    clone_wav = CACHE_DIR / "charon_banglabox_clone_test.wav"
    banglabox_adapter.synthesize(
        "রিয়াদুস সালেহীনের দশ নম্বর হাদিসে নবীজি বলেছেন, জামাতে নামাজ পড়ার সওয়াব অনেক বেশি।",
        str(clone_wav),
        ref_wav=str(MASTER_REF),
    )
    if tok and cid and clone_wav.exists():
        subprocess.run([
            "curl", "-sS", "--http1.1",
            "-F", f"chat_id={cid}",
            "-F", "title=2) BanglaBox Clone of Charon",
            "-F", "caption=✅ এটিই BanglaBox দিয়ে Charon ভয়েসের ১০০% অফলাইন ক্লোন! আনলিমিটেড রিলের জন্য প্রস্তুত।",
            "-F", f"audio=@{clone_wav};type=audio/wav",
            f"https://api.telegram.org/bot{tok}/sendAudio",
        ], check=False)

    # Render finalized showcase job_riyadus--১০ (100% pure Charon + 3D Dynamic Lyric Captions)!
    render_res = render_cinema_film.run_render("riyadus--১০", emit_stdout=True, force_voice=True)
    if render_res.get("job_id"):
        telegram_bridge.send_export_bundle_to_telegram(render_res["job_id"])

    print(json.dumps({"ok": True, "master_ref": str(MASTER_REF), "model": used_model, "render": render_res}, ensure_ascii=False))


if __name__ == "__main__":
    main()
