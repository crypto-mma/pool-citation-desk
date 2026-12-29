"""Chunks, SHA-256, Merkle root and the T0 manifest. The browser verifier repeats this arithmetic."""

from hashlib import sha256
import json

MAX_CHUNK = 95 * 1024  # 97,280 bytes, under Turbo's 107,520-byte free item limit


def canonical(value):
    """One byte string per value: sorted keys, no spaces, ASCII only."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()


def split(rows, limit=MAX_CHUNK):
    """Pack rows into JSONL chunks in order. A row is never cut in half."""
    chunks, current = [], b""
    for row in rows:
        line = canonical(row) + b"\n"
        if len(line) > limit:
            raise ValueError(f"One row is {len(line)} bytes, over the {limit}-byte chunk limit")
        if len(current) + len(line) > limit:
            chunks.append(current)
            current = b""
        current += line
    return chunks + [current] if current else chunks


def merkle_root(digests):
    """Binary tree over chunk SHA-256 values. Leaves and nodes are prefixed 00 and 01 so one can't pose as the other."""
    if not digests:
        raise ValueError("Nothing to seal")
    level = [sha256(b"\0" + bytes.fromhex(d)).digest() for d in digests]
    while len(level) > 1:
        pairs = [level[i:i + 2] for i in range(0, len(level), 2)]
        level = [sha256(b"\1" + b"".join(p)).digest() if len(p) == 2 else p[0] for p in pairs]
    return level[0].hex()


def t0_manifest(run_id, window, chunks, model_ids=(), nosana_job_txs=(), chunk_tx_ids=None):
    digests = [sha256(c).hexdigest() for c in chunks]
    return {"run_id": run_id, "window_utc": window, "chunk_tx_ids": list(chunk_tx_ids or [None] * len(chunks)),
            "chunk_sha256s": digests, "merkle_root": merkle_root(digests), "model_ids": list(model_ids),
            "nosana_job_txs": list(nosana_job_txs)}
