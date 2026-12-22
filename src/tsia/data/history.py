"""只讀查詢、交易日與資料覆蓋檢查。"""

from tsia.data.store import cutoff


def session(db, market, day, asof):
    if market not in ("tw", "ot"):
        raise ValueError("market")
    t = cutoff(asof)
    traded = db.execute(
        "select count(*) from pit(?) where feed in (?,?) and asof_period_end=? and quality_status='OK'",
        [t, market + "index", market + "trades", day],
    ).fetchone()[0]
    if market == "tw":
        row = db.execute(
            "select value->>'scheduled_open' from pit(?) where feed='calendar' and asof_period_end=?",
            [t, day],
        ).fetchone()
        if row and row[0] == "false":
            return "CONFLICT" if traded else "CLOSED"
        if row and not traded:
            return "SCHEDULED"
    if traded:
        return "OPEN"
    if db.execute(
        "select count(*) from pit(?) where feed='fm_calendar' and asof_period_end=?",
        [t, day],
    ).fetchone()[0]:
        return "SCHEDULED"
    return "WEEKEND" if day.weekday() >= 5 else "UNKNOWN"


def universe(db, market, day, asof):
    if market not in ("tw", "ot"):
        raise ValueError("market")
    # Match the exact master vintage. Never reconstruct past membership from today's list.
    return db.execute(
        """
    with visible as (select * from pit(?)), known as (select * from visible where asof_period_end=?)
    , prices as (
        select p.*,s.instrument_id as csv_id,s.value as csv_value,s.quality_status as csv_status,
        cast(p.value->>'close' as decimal(24,8))<>cast(s.value->>'close' as decimal(24,8)) as conflict
        from (select * from known where feed=?) p
        full outer join (select * from known where feed='twstock') s using(instrument_id)
    )
    select m.instrument_id,m.value->>'name',m.value->>'listed',
    if(p.conflict,NULL,coalesce(p.value,p.csv_value)),
    if(p.conflict,'CONFLICT',coalesce(p.quality_status,p.csv_status,'NOT_EVALUABLE')) as price_status
    from known m left join prices p on m.instrument_id=coalesce(p.instrument_id,p.csv_id)
    where m.feed=? and cast(m.value->>'listed' as date)<=?
    and not exists (
        select 1 from visible d where d.feed in ('twdelist','fm_delist')
        and d.instrument_id=m.instrument_id
        and d.asof_period_end between cast(m.value->>'listed' as date) and m.asof_period_end
    )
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
    if db.execute(
        "select count(*) from facts where source_id='S13' or starts_with(feed,'fm_')"
    ).fetchone()[0]:
        from tsia.data.finmind_review import verify_store

        verify_store(db, Path(root))
    violations = db.execute("""
    select count(*) from facts where available_at<>first_seen_at or available_at>ingested_at
    or (published_at is not null and published_at>available_at)
    or (quality_status='MISSING')<>(missing_reason is not null)
    or not exists (select 1 from ingestion_log l where facts.feed=l.feed and facts.raw_hash=l.raw_hash and l.status='OK')
    """).fetchone()[0]
    conflicts = db.execute("""
        with visible as (select * from pit(current_timestamp) where feed in ('twprice','twstock','twtrades','twindex','otindex','ottrades','calendar'))
        select count(*) from visible a join visible b using(asof_period_end)
        where (a.feed='calendar' and b.feed in ('twtrades','twindex') and (a.value->>'scheduled_open')='false')
        or (a.feed in ('twindex','otindex') and b.feed=left(a.feed,2)||'trades'
          and cast(a.value->>'close' as decimal(24,8))<>cast(b.value->>'close' as decimal(24,8)))
        or (a.feed='twstock' and b.feed='twprice' and a.instrument_id=b.instrument_id
          and cast(a.value->>'close' as decimal(24,8))<>cast(b.value->>'close' as decimal(24,8)))
    """).fetchone()[0]
    if conflicts:
        raise ValueError("conflicting official data")
    if violations:
        raise ValueError("lineage")


def freshness(feed, period, asof):
    import json
    from zoneinfo import ZoneInfo

    from tsia.config import ROOT

    if feed.startswith("fm_"):
        return "SCHEDULE_ONLY" if feed == "fm_calendar" else "HISTORICAL_ONLY"
    if feed in ("calendar", "twrights", "otrights"):
        return "SCHEDULE_ONLY"
    limits = json.loads((ROOT / "configs/freshness.json").read_bytes())[
        "maximum_calendar_days"
    ]
    days = (cutoff(asof).astimezone(ZoneInfo("Asia/Taipei")).date() - period).days
    if days < 0:
        raise ValueError("future period")
    return (
        "STALE"
        if days
        > limits[
            "quarter"
            if feed[2:].startswith(("income", "balance"))
            else "tdcc"
            if feed == "tdcc"
            else feed[2:]
        ]
        else "WITHIN_LIMIT"
    )
