import logging
import time
from datetime import UTC, datetime
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, build_opener

from tsia.config import ROOT
from tsia.data.backfill import backfill
from tsia.data.history import freshness, verify
from tsia.data.sources import IDS, SUPPLEMENT, URLS
from tsia.data.store import audit, connect, ingest


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(key):
    opener = build_opener(NoRedirect)
    for attempt in range(2):
        try:
            with opener.open(URLS[key], timeout=20) as response:
                data = response.read(32_000_001)
                if len(data) > 32_000_000:
                    raise ValueError("size")
                return data, response.headers.get("Content-Disposition", "")
        except (URLError, TimeoutError):
            if attempt:
                raise
            time.sleep(3)


def run(args):
    root = ROOT / "storage"
    if len(args) == 3 and args[:2] == ["backfill", "--source"] and args[2] in URLS:
        with connect(root) as db:
            print("BACKFILL", args[2], backfill(db, root, args[2]))
        return 0
    if args == ["audit"]:
        failed = False
        with connect(root) as db:
            verify(db, root)
            results = audit(db)
            missing = set(URLS) - {row[0] for row in results}
            if missing:
                print("NOT_AVAILABLE", sorted(missing))
                failed = True
            print("feed start end rows missing latest_available_utc freshness")
            for row in results:
                state = freshness(row[0], row[2], datetime.now(UTC))
                print(*row, state)
                failed |= state == "STALE"
            for row in db.execute(
                "select feed,status,rejected from ingestion_log qualify row_number() over(partition by feed order by ingested_at desc)=1 and status!='OK'"
            ).fetchall():
                print(*row)
                failed = True
        return int(failed)
    if (
        len(args) != 3
        or args[:2] != ["ingest", "--source"]
        or args[2] not in [*URLS, "all", "supplement"]
    ):
        print("NOT_IMPLEMENTED")
        return 2
    failed = False
    with connect(root) as db:
        feeds = {"all": URLS, "supplement": SUPPLEMENT}.get(args[2], [args[2]])
        for key in feeds:
            time.sleep(1.5)
            try:
                status, n, errors = ingest(db, root, key, *fetch(key))
                print(key, status, n, errors, flush=True)
                failed |= status == "QUARANTINE"
            except (OSError, ValueError) as e:
                failed = True
                logging.error("%s %s", key, type(e).__name__)
                db.execute(
                    "insert into ingestion_log values (?,?,?,NULL,NULL,?,'FAILED',0,1)",
                    [key, IDS[key], URLS[key], datetime.now(UTC)],
                )
    return int(failed)
