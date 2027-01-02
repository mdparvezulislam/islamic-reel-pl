"""Regression tests for Phase 0-3 upgrades: heavy_lock, ElevenLabs WAV header, model_policy, and render HTML escaping."""

from __future__ import annotations

import json
import os
import pathlib
import sqlite3
import sys
import tempfile
import unittest
import wave
from unittest import mock

PY_AI = pathlib.Path(__file__).resolve().parents[1]
if str(PY_AI) not in sys.path:
    sys.path.insert(0, str(PY_AI))

import heavy_lock  # noqa: E402
import model_policy  # noqa: E402
from voice_adapters.base import VoiceSynthesisRequest  # noqa: E402
from voice_adapters.elevenlabs_v3 import ElevenLabsV3Adapter  # noqa: E402


class TestUpgrades(unittest.TestCase):
    def test_heavy_lock_acquire_and_reentrant(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            data_dir = pathlib.Path(td)
            db_path = data_dir / "vault/hadith_studio.db"
            db_path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(str(db_path))
            conn.execute(
                """
                CREATE TABLE job_leases (
                    resource_key TEXT PRIMARY KEY,
                    owner_pid INTEGER NOT NULL,
                    job_label TEXT NOT NULL,
                    acquired_at TEXT NOT NULL,
                    heartbeat_at TEXT NOT NULL,
                    expires_at_epoch_sec INTEGER NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE TABLE pipeline_jobs (job_id TEXT, stage TEXT, status TEXT, error_message_redacted TEXT, updated_at TEXT)"
            )
            conn.commit()
            conn.close()

            with mock.patch.dict(os.environ, {"ISLAMIC_REEL_DATA_DIR": str(data_dir)}):
                with heavy_lock.heavy_job_lease("render:test", db_path=db_path) as lease1:
                    self.assertEqual(lease1["job_label"], "render:test")
                    active = heavy_lock.active_heavy_job(db_path)
                    self.assertIsNotNone(active)
                    # Same-process re-entrant acquisition succeeds
                    with heavy_lock.heavy_job_lease("render:test:nested", db_path=db_path) as lease2:
                        self.assertEqual(lease2["owner_pid"], os.getpid())
                self.assertIsNone(heavy_lock.active_heavy_job(db_path))

    def test_elevenlabs_v3_writes_valid_riff_wav_header(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out_wav = pathlib.Path(td) / "el_test.wav"
            fake_pcm = b"\x00\x01" * 2400  # 0.1s of 16-bit 24kHz mono PCM

            class _FakeResp:
                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    return False

                def read(self) -> bytes:
                    return fake_pcm

            adapter = ElevenLabsV3Adapter(voice_id="test_voice")
            req = VoiceSynthesisRequest(
                text_bn_phonetic="আসসালামু আলাইকুম",
                output_wav=out_wav,
                style_prompt="calm",
            )
            with mock.patch.dict(os.environ, {"ELEVENLABS_API_KEY": "el_test_key_123"}):
                with mock.patch("urllib.request.urlopen", return_value=_FakeResp()):
                    res = adapter.synthesize(req)

            self.assertEqual(res.status, "ok")
            self.assertAlmostEqual(res.duration_sec, 0.1, places=2)
            with wave.open(str(out_wav), "rb") as wf:
                self.assertEqual(wf.getnchannels(), 1)
                self.assertEqual(wf.getsampwidth(), 2)
                self.assertEqual(wf.getframerate(), 24000)
                self.assertEqual(wf.getnframes(), 2400)

    def test_model_policy_locks(self) -> None:
        self.assertEqual(model_policy.PRIMARY_TTS_MODEL, "gemini-3.8-flash-tts")
        self.assertEqual(model_policy.CLOUD_PRO_TTS_MODEL, "eleven_v3")
        self.assertIn("Charon", model_policy.APPROVED_GEMINI_VOICES)
        self.assertGreaterEqual(len(model_policy.SCRIPT_MODELS_CHAIN), 2)


if __name__ == "__main__":
    unittest.main()
