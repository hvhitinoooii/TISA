"""Replay approved local snapshots without backdating availability."""

import json
from hashlib import sha256
from pathlib import Path

from tsia.data.normalizer import normalize, rows
from tsia.data.sources import URLS
from tsia.data.store import ingest


def backfill(db, root, key):
    folder = Path(root) / "inbox" / key
    manifests = sorted(folder.glob("*.json"))
    if key not in URLS or not manifests or len(manifests) > 31:
        raise ValueError("batch")
    added = 0
    for path in manifests:
        item = json.loads(path.read_bytes())
        if item["source_url"] != URLS[key] or item["license_reviewed"] is not True:
            raise ValueError("provenance")
        raw = path.with_suffix(".raw").read_bytes()
        if sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError("hash")
        filename = item.get("content_disposition", "")
        if db.execute(
            "select count(*) from ingestion_log where feed=? and raw_hash=? and status='OK'",
            [key, item["sha256"]],
        ).fetchone()[0]:
            continue
        # Local historical imports must never supersede newer observations.
        known = {
            r[0]
            for r in db.execute(
                "select source_record_id from facts where feed=?", [key]
            ).fetchall()
        }
        for row in rows(key, raw):
            symbol, period, suffix, *_ = normalize(key, row, filename)
            if f"{key}:{symbol}:{period}:{suffix}" in known:
                raise ValueError("overlapping revision")
        status, count, _ = ingest(db, root, key, raw, filename)
        if status == "QUARANTINE":
            raise ValueError("quarantine")
        added += count
    return added
