"""Backwards-compatible alias for `BanglaBoxBnAdapter` (`EMTIAZZ/banglabox-bangladeshi-bangla-tts`).

HARD RULE: Never clone any real Islamic scholar's voice without explicit written consent.
"""

from __future__ import annotations

from .banglabox_bn import (
    DATASET_WARNING,
    HARD_EXCLUDED_MODELS,
    MODEL_ID,
    MODEL_LICENSE,
    BanglaBoxBnAdapter,
)


class ChatterboxBnAdapter(BanglaBoxBnAdapter):
    """Alias preserving previous class name while enforcing mandatory consent gate."""

    adapter_id = "chatterbox_bn"


__all__ = [
    "DATASET_WARNING",
    "HARD_EXCLUDED_MODELS",
    "MODEL_ID",
    "MODEL_LICENSE",
    "BanglaBoxBnAdapter",
    "ChatterboxBnAdapter",
]
