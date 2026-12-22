"""只讀查詢、交易日與資料覆蓋檢查。"""

from tsia.data.store import cutoff


def session(db, market, day, asof):
    if market not in ("tw", "ot"):
        raise ValueError("market")
    t = cutoff(asof)
    if db.execute(
        "select count(*) from pit(?) where feed=? and asof_period_end=? and quality_status='OK'",
        [t, market + "index", day],
    ).fetchone()[0]:
        return "OPEN"
    if market == "tw":
        row = db.execute(
            "select value->>'scheduled_open' from pit(?) where feed='calendar' and asof_period_end=?",
            [t, day],
        ).fetchone()
        if row:
            return "SCHEDULED" if row[0] == "true" else "CLOSED"
    return "WEEKEND" if day.weekday() >= 5 else "UNKNOWN"


def universe(db, market, day, asof):
    if market not in ("tw", "ot"):
        raise ValueError("market")
    # Match the exact master vintage. Never reconstruct past membership from today's list.
    return db.execute(
        """
    with known as (select * from pit(?) where asof_period_end=?)
    select m.instrument_id,m.value->>'name',m.value->>'listed',p.value,
    coalesce(p.quality_status,'NOT_EVALUABLE') as price_status
    from known m left join known p on m.instrument_id=p.instrument_id and p.feed=?
    where m.feed=? and cast(m.value->>'listed' as date)<=?
    order by 1""",
        [cutoff(asof), day, market + "price", market + "master", day],
    ).fetchall()


def resolve(members, name):
    hits = [r[0] for r in members if name in (r[0], r[1])]
    if len(hits) != 1:
        raise ValueError("unknown or ambiguous")
    return hits[0]


def verify(db, root):
    from hashlib import sha256
    from pathlib import Path

    for key, digest in db.execute(
        "select distinct feed,raw_hash from ingestion_log where raw_hash is not null"
    ).fetchall():
        if (
            sha256((Path(root) / "raw" / key / digest).read_bytes()).hexdigest()
            != digest
        ):
            raise ValueError("raw hash mismatch")
    violations = db.execute("""
    select count(*) from facts where available_at<>first_seen_at or available_at>ingested_at
    or (published_at is not null and published_at>available_at)
    or (quality_status='MISSING')<>(missing_reason is not null)
    or not exists (select 1 from ingestion_log l where facts.feed=l.feed and facts.raw_hash=l.raw_hash and l.status='OK')
    """).fetchone()[0]
    if violations:
        raise ValueError("lineage")


def freshness(feed, period, asof):
    import json
    from zoneinfo import ZoneInfo

    from tsia.config import ROOT

    if feed == "calendar":
        return "SCHEDULE_ONLY"
    limits = json.loads((ROOT / "configs/freshness.json").read_bytes())[
        "maximum_calendar_days"
    ]
    days = (cutoff(asof).astimezone(ZoneInfo("Asia/Taipei")).date() - period).days
    if days < 0:
        raise ValueError("future period")
    return (
        "STALE"
        if days > limits["tdcc" if feed == "tdcc" else feed[2:]]
        else "WITHIN_LIMIT"
    )
