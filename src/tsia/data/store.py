import csv
import json
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo

import duckdb

from tsia.data.normalizer import normalize, rows
from tsia.data.sources import IDS, URLS

DDL = """
create table if not exists ingestion_log(
 feed varchar,source_id varchar,source_url varchar,raw_hash varchar,first_seen_at timestamptz,
 ingested_at timestamptz,status varchar,accepted integer,rejected integer);
create table if not exists facts(
 feed varchar,source_id varchar,source_url varchar,raw_hash varchar,
 source_record_id varchar,instrument_id varchar,asof_period_end date, published_at timestamptz,
 first_seen_at timestamptz,available_at timestamptz,ingested_at timestamptz,
 revision_id varchar,value json,unit varchar,currency varchar,quality_status varchar,missing_reason varchar);
create table if not exists quality_issues(feed varchar,raw_hash varchar,row_number integer,reason varchar);
create or replace macro pit(cutoff) as table
 select * from facts where available_at <= cutoff
 qualify row_number() over(partition by feed,source_record_id order by available_at desc,ingested_at desc)=1;
"""


def connect(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    db = duckdb.connect(str(root / "pit.duckdb"))
    db.execute("set timezone='UTC'")
    db.execute(DDL)
    return db


def cutoff(value):
    if value.utcoffset() is None:
        raise ValueError("timezone")
    return value.astimezone(UTC)


def query(db, key, asof):
    return db.execute(
        "select * from pit(?) where feed=? order by source_record_id",
        [cutoff(asof), key],
    ).fetchall()


def ingest(db, root, key, raw, filename=""):
    if key.startswith("fm_"):
        from tsia.data.finmind import records as reviewed_records
        from tsia.data.finmind_review import APPROVED, MANIFEST, checked_url, require

        name = key[3:]
        require(name in APPROVED, "not approved")
        meta = json.loads(MANIFEST.read_bytes())[name]
        require(sha256(raw).hexdigest() == meta["sha256"], "not reviewed")
        url = checked_url(name, meta["url"])
        source_id = "S13"
    else:
        url = URLS[key]
        source_id = IDS[key]
    now = datetime.now(UTC)
    seen = now

    digest = sha256(raw).hexdigest()
    folder = Path(root) / "raw" / key
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / digest
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("hash")
    else:
        with path.open("xb") as fp:
            fp.write(raw)
    last = db.execute(
        "select raw_hash,first_seen_at from ingestion_log where feed=? and status='OK' order by first_seen_at desc limit 1",
        [key],
    ).fetchone()
    if last and seen <= last[1]:
        raise ValueError("non-monotonic capture")
    if last and last[0] == digest and key != "twmargin":
        db.execute(
            "insert into ingestion_log values (?,?,?,?,?,?, 'OK',0,0)",
            [key, source_id, url, digest, seen, now],
        )
        return "UNCHANGED", 0, 0
    issues = []
    records = {}
    duplicates = set()
    try:
        batch = reviewed_records(name, raw) if source_id == "S13" else rows(key, raw)
        for i, r in enumerate(batch, 1):
            try:
                symbol, period, suffix, value, unit, currency = (
                    r if source_id == "S13" else normalize(key, r, filename)
                )
                if (
                    key not in ("calendar", "twrights", "otrights", "fm_calendar")
                    and period > seen.astimezone(ZoneInfo("Asia/Taipei")).date()
                ):
                    raise ValueError("future period")
                rid = f"{key}:{symbol}:{period}:{suffix}"
                if rid in records or rid in duplicates:
                    duplicates.add(rid)
                    records.pop(rid, None)
                    raise ValueError("duplicate")
                missing = [k for k, v in value.items() if v is None or v == ""]
                revision = sha256(
                    json.dumps([value, unit, currency], sort_keys=True).encode()
                ).hexdigest()
                records[rid] = dict(
                    rid=rid,
                    symbol=symbol,
                    period=period.isoformat(),
                    revision=revision,
                    payload=json.dumps(value),
                    unit=unit,
                    currency=currency,
                    reason=",".join(missing) or None,
                )
            except (ValueError, KeyError, TypeError, AttributeError, IndexError) as e:
                issues.append([key, digest, i, str(e)[:120]])
    except (ValueError, TypeError, csv.Error) as e:
        issues.append([key, digest, 0, type(e).__name__])
    if not records and not issues:
        issues.append([key, digest, 0, "EMPTY"])
    # Fail the entire batch on structural ambiguity. Raw bytes remain isolated.
    status = "QUARANTINE" if issues else "OK"
    header = [key, source_id, url, digest]
    db.begin()
    count = 0
    try:
        if issues:
            db.executemany("insert into quality_issues values (?,?,?,?)", issues)
        else:
            with NamedTemporaryFile(
                dir=root, suffix=".ndjson", delete=False, mode="w", encoding="utf8"
            ) as tmp:
                for row in records.values():
                    tmp.write(json.dumps(row) + "\n")
            try:
                count = db.execute(
                    """
                insert into facts
                select ?,?,?,?,rid,symbol,period::date,NULL,?,?,?,revision,payload::json,unit,currency,
                if(reason is null,'OK','MISSING'),reason
                from read_json(?,format='newline_delimited',columns={
                 rid:'VARCHAR',symbol:'VARCHAR',period:'VARCHAR',revision:'VARCHAR',payload:'VARCHAR',
                 unit:'VARCHAR',currency:'VARCHAR',reason:'VARCHAR'}) b
                anti join (select source_record_id,revision_id from pit(?) where feed=?) f
                on b.rid=f.source_record_id and b.revision=f.revision_id
                """,
                    header + [seen, seen, datetime.now(UTC), tmp.name, seen, key],
                ).fetchone()[0]
            finally:
                Path(tmp.name).unlink(missing_ok=True)
        db.execute(
            "insert into ingestion_log values (?,?,?,?,?,?,?,?,?)",
            header
            + [
                seen,
                datetime.now(UTC),
                status,
                len(records) if not issues else 0,
                len(issues),
            ],
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    return status, count, len(issues)


def audit(db):
    return db.execute("""select feed,min(asof_period_end),max(asof_period_end),count(*),
      count(*) filter(where quality_status='MISSING'),max(available_at)
      from pit(current_timestamp) group by feed order by feed""").fetchall()
