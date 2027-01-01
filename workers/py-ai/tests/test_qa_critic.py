"""Unit tests for workers/py-ai/qa_critic_check.py."""

from __future__ import annotations

import pathlib
import sys
import unittest

PY_AI_DIR = pathlib.Path(__file__).resolve().parents[1]
if str(PY_AI_DIR) not in sys.path:
    sys.path.insert(0, str(PY_AI_DIR))

import qa_critic_check  # noqa: E402


def _make_valid_critique(default_score: float = 9.0) -> dict:
    scores = {}
    for cat in qa_critic_check.REQUIRED_CATEGORIES:
        scores[cat] = {
            "score": default_score,
            "visual_evidence": f"Verified {cat} cleanly on f01, f05, and f12 against Style Bible.",
            "frame_refs": ["f01", "f05", "f12"],
            "fix_suggestion": None,
        }
    return {
        "critic_agent_id": "hadith-video-critic/v1",
        "contact_sheet_path": "cache/qa_sheet.png",
        "style_bible_path": "styles/ISLAMIC_3D_STYLE_BIBLE.md",
        "pass_threshold": 8.0,
        "scores": scores,
        "min_category_score": default_score,
        "average_score": default_score,
        "blocking_categories": [],
        "verdict": "PASS",
        "reviewed_at": "2027-01-01T10:00:00Z",
    }


class TestQaCriticCheck(unittest.TestCase):
    def test_valid_critique_passes(self) -> None:
        res = qa_critic_check.validate_independent_critique(_make_valid_critique(9.0))
        self.assertTrue(res["valid"])
        self.assertTrue(res["passed"])
        self.assertEqual(res["verdict"], "PASS")
        self.assertEqual(res["blocking_categories"], [])

    def test_score_below_eight_triggers_needs_fix(self) -> None:
        c = _make_valid_critique(8.5)
        c["scores"]["lighting_atmosphere"]["score"] = 7.5
        res = qa_critic_check.validate_independent_critique(c)
        self.assertFalse(res["passed"])
        self.assertEqual(res["verdict"], "NEEDS_FIX")
        self.assertEqual(res["blocking_categories"], ["lighting_atmosphere"])

    def test_ethics_or_grade_source_below_eight_blocks(self) -> None:
        c = _make_valid_critique(9.0)
        c["scores"]["reference_badge_grade_source"]["score"] = 6.0
        res = qa_critic_check.validate_independent_critique(c)
        self.assertFalse(res["passed"])
        self.assertEqual(res["verdict"], "BLOCKED")
        self.assertIn("reference_badge_grade_source", res["blocking_categories"])

    def test_unproven_ten_out_of_ten_rejected(self) -> None:
        c = _make_valid_critique(9.0)
        c["scores"]["visual_fidelity"] = {
            "score": 10.0,
            "visual_evidence": "Looks great",
            "frame_refs": [],
        }
        res = qa_critic_check.validate_independent_critique(c)
        self.assertFalse(res["valid"])
        self.assertFalse(res["passed"])
        self.assertIn("visual_fidelity", res["blocking_categories"])

    def test_proven_ten_out_of_ten_allowed(self) -> None:
        res = qa_critic_check.validate_independent_critique(_make_valid_critique(10.0))
        self.assertTrue(res["valid"])
        self.assertTrue(res["passed"])

    def test_parse_ebur128_summary_and_targets(self) -> None:
        sample = """
[Parsed_ebur128_0 @ 0x1] Summary:
  Integrated loudness:
    I:         -14.2 LUFS
    Threshold: -24.5 LUFS
  True peak:
    Peak:       -1.3 dBFS
"""
        parsed = qa_critic_check.parse_ebur128_summary(sample)
        self.assertAlmostEqual(parsed["integrated_lufs"], -14.2)
        self.assertAlmostEqual(parsed["true_peak_dbtp"], -1.3)
        self.assertEqual(
            qa_critic_check.validate_loudness_targets(parsed["integrated_lufs"], parsed["true_peak_dbtp"]),
            [],
        )
        bad = qa_critic_check.validate_loudness_targets(-20.4, -0.2)
        self.assertEqual(len(bad), 2)


if __name__ == "__main__":
    unittest.main()
