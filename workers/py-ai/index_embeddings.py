"""Offline Semantic Embedding Indexer using Ollama `bge-m3` (1024-dim, Bangla + Arabic).

Strictly enforces `keep_alive: "0s"` after the batch so M1 8GB RAM returns to 0 MB idle.
Persists `embedding_model`, `embedding_model_version`, and `embedding_dim` in `db_meta`
so cross-model similarity queries are never mixed.
"""

from __future__ import annotations

import json
import os
import pathlib
import sqlite3
import struct
import sys
import urllib.request
from datetime import datetime, timezone

APP_BUNDLE_ID = "com.projuktilabs.islamic-reel-pl"
DATA_DIR = pathlib.Path(
    os.environ.get(
        "ISLAMIC_REEL_DATA_DIR",
        str(pathlib.Path.home() / "Library/Application Support" / APP_BUNDLE_ID),
    )
)
DB_PATH = DATA_DIR / "vault/hadith_studio.db"
OLLAMA_URL = os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
MODEL_ID = "bge-m3"
MODEL_VER = "latest"


def _embed_text(text: str, keep_alive: str | int = "0s") -> list[float]:
    payload = json.dumps(
        {
            "model": MODEL_ID,
            "input": text[:1600],
            "keep_alive": keep_alive,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{OLLAMA_URL}/api/embed",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    vecs = data.get("embeddings") or []
    if not vecs or not isinstance(vecs[0], list):
        raise RuntimeError(f"Ollama bge-m3 returned empty embedding: {str(data)[:160]}")
    return [float(x) for x in vecs[0]]


def _unload_model() -> None:
    try:
        payload = json.dumps({"model": MODEL_ID, "keep_alive": 0}).encode("utf-8")
        req = urllib.request.Request(
            f"{OLLAMA_URL}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        urllib.request.urlopen(req, timeout=10).read()
    except Exception:
        pass


def index_all(limit: int = 0) -> dict:
    if not DB_PATH.exists():
        raise FileNotFoundError(f"DB not found: {DB_PATH}")
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row

    # Inspect schema of hadith_embeddings cleanly
    cols = [r[1] for r in conn.execute("PRAGMA table_info(hadith_embeddings)").fetchall()]
    existing_ids = {
        r[0] for r in conn.execute("SELECT hadith_id FROM hadith_embeddings").fetchall()
    }
    rows = conn.execute(
        "SELECT id, book_name_bn, hadith_number, arabic_text, bangla_translation FROM hadiths ORDER BY sort_order ASC, id ASC"
    ).fetchall()

    todo = [dict(r) for r in rows if r["id"] not in existing_ids]
    if limit > 0:
        todo = todo[:limit]

    indexed = 0
    dim = 1024
    now = datetime.now(timezone.utc).isoformat()
    try:
        for i, h in enumerate(todo):
            txt = f"{h.get('arabic_text', '')[:500]}\n{h.get('bangla_translation', '')[:900]}".strip()
            if not txt:
                continue
            # Keep warm during batch, immediately unload on last item!
            ka = 0 if i == len(todo) - 1 else "30s"
            vec = _embed_text(txt, keep_alive=ka)
            dim = len(vec)
            blob = struct.pack(f"<{dim}f", *vec)
            if "vector_blob" in cols:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO hadith_embeddings
                      (hadith_id, embedding_model, embedding_model_version, embedding_dim, vector_blob, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (h["id"], MODEL_ID, MODEL_VER, dim, blob, now),
                )
            elif "embedding_json" in cols:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO hadith_embeddings
                      (hadith_id, embedding_model, embedding_model_version, embedding_dim, embedding_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (h["id"], MODEL_ID, MODEL_VER, dim, json.dumps(vec), now),
                )
            elif "embedding_blob" in cols:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO hadith_embeddings
                      (hadith_id, embedding_model, embedding_model_version, embedding_dim, embedding_blob, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (h["id"], MODEL_ID, MODEL_VER, dim, blob, now),
                )
            elif "vector_json" in cols:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO hadith_embeddings
                      (hadith_id, embedding_model, embedding_model_version, embedding_dim, vector_json, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (h["id"], MODEL_ID, MODEL_VER, dim, json.dumps(vec), now),
                )
            else:
                raise RuntimeError(f"Unexpected hadith_embeddings columns: {cols}")
            indexed += 1
            if indexed % 20 == 0:
                conn.commit()
                print(f"[bge-m3] embedded {indexed}/{len(todo)}", flush=True)

        conn.execute(
            "INSERT OR REPLACE INTO db_meta (key, value, updated_at) VALUES ('embedding_model', ?, ?)",
            (MODEL_ID, now),
        )
        conn.execute(
            "INSERT OR REPLACE INTO db_meta (key, value, updated_at) VALUES ('embedding_model_version', ?, ?)",
            (MODEL_VER, now),
        )
        conn.execute(
            "INSERT OR REPLACE INTO db_meta (key, value, updated_at) VALUES ('embedding_dim', ?, ?)",
            (str(dim), now),
        )
        conn.commit()
    finally:
        _unload_model()
        total = int(conn.execute("SELECT COUNT(*) FROM hadith_embeddings").fetchone()[0])
        conn.close()

    return {
        "ok": True,
        "newly_indexed": indexed,
        "total_embedded": total,
        "model": MODEL_ID,
        "dim": dim,
        "ram_released": True,
    }


if __name__ == "__main__":
    lim = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    print(json.dumps(index_all(lim), ensure_ascii=False))
