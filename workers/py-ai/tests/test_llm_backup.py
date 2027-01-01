"""Unit tests for workers/py-ai/llm_backup.py (Groq + OpenRouter optional backup)."""

from __future__ import annotations

import os
import pathlib
import sys
import unittest
from unittest import mock

PY_AI_DIR = pathlib.Path(__file__).resolve().parents[1]
if str(PY_AI_DIR) not in sys.path:
    sys.path.insert(0, str(PY_AI_DIR))

import caption_writer  # noqa: E402
import llm_backup  # noqa: E402


class TestLlmBackup(unittest.TestCase):
    def test_silent_noop_when_no_keys_configured(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=True), mock.patch.object(
            llm_backup, "_read_env_dict", return_value={}
        ):
            self.assertFalse(llm_backup.has_any_key())
            self.assertIsNone(llm_backup.generate_json("hello", label="test"))

    def test_parse_json_payload_handles_fences_and_preamble(self) -> None:
        fenced = '```json\n{"title": "নিয়তের গুরুত্ব", "hook": "কাজ নির্ভর করে নিয়তে", "body": "সহীহ"}\n```'
        self.assertEqual(llm_backup.parse_json_payload(fenced)["title"], "নিয়তের গুরুত্ব")

        with_preamble = 'Here is the JSON:\n[{"narration_bn": "হুক", "caption_bn": "হুক", "pill": "শুরু"}]'
        parsed = llm_backup.parse_json_payload(with_preamble)
        self.assertIsInstance(parsed, list)
        self.assertEqual(parsed[0]["pill"], "শুরু")

    def test_groq_success_short_circuits_openrouter(self) -> None:
        env = {"GROQ_API_KEY": "gsk_test_secret_123456", "OPENROUTER_API_KEY": "sk-or-test-999999"}
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(
            llm_backup, "_read_env_dict", return_value={}
        ), mock.patch.object(
            llm_backup,
            "_post_chat_completion",
            return_value='{"title": "সময়ের মূল্য", "hook": "আজকের কাজ কাল রাখবেন না", "body": "শিক্ষা"}',
        ) as mocked_post:
            out = llm_backup.generate_json("prompt", label="copy")
            self.assertIsInstance(out, dict)
            self.assertEqual(mocked_post.call_count, 1)
            self.assertIn("groq.com", mocked_post.call_args.args[0])

    def test_groq_failure_falls_back_to_openrouter(self) -> None:
        env = {"GROQ_API_KEY": "gsk_test_secret_123456", "OPENROUTER_API_KEY": "sk-or-test-999999"}

        def _fake_post(endpoint: str, *_args, **_kwargs) -> str:
            if "groq.com" in endpoint:
                raise RuntimeError("HTTP 429: rate limit exceeded")
            return '{"beats": [{"narration_bn": "১", "caption_bn": "১", "pill": "হুক"}]}'

        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(
            llm_backup, "_read_env_dict", return_value={}
        ), mock.patch.object(llm_backup, "_post_chat_completion", side_effect=_fake_post):
            out = llm_backup.generate_json("prompt", label="beats")
            self.assertIsInstance(out, dict)
            self.assertIn("beats", out)

    def test_secret_redaction_strips_raw_key(self) -> None:
        raw_secret = "gsk_SuperSecretKeyValue987654"
        cleaned = llm_backup._redact(f"Auth failed for {raw_secret}", raw_secret)
        self.assertNotIn(raw_secret, cleaned)
        self.assertIn("[REDACTED]", cleaned)

    def test_caption_sanitize_rejects_english_leak_and_strips_emojis(self) -> None:
        good = caption_writer._sanitize_copy_payload(
            {
                "title": "✨ নিয়ত কেন আসল? | হাদিস ১",
                "hook": "প্রতিটি কাজের মূল ভিত্তি আমাদের নিয়ত।",
                "body": "মন পরিষ্কার রাখুন এবং আল্লাহর জন্য কাজ করুন।",
            }
        )
        self.assertIsNotNone(good)
        self.assertNotIn("✨", good["title"])

        bad = caption_writer._sanitize_copy_payload(
            {
                "title": "Why Intention Matters Today | হাদিস ১",
                "hook": "প্রতিটি কাজের মূল ভিত্তি আমাদের নিয়ত।",
                "body": "শিক্ষা",
            }
        )
        self.assertIsNone(bad)

    def test_status_returns_masked_hints_only(self) -> None:
        env = {"GROQ_API_KEY": "gsk_1234567890abcdef", "OPENROUTER_API_KEY": ""}
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(
            llm_backup, "_read_env_dict", return_value={}
        ):
            st = llm_backup.get_status()
            self.assertTrue(st["groq"]["configured"])
            self.assertEqual(st["groq"]["hint"], "gsk_...cdef")
            self.assertNotIn("1234567890", str(st))
            self.assertFalse(st["openrouter"]["configured"])


if __name__ == "__main__":
    unittest.main()
