"""Local-only recheck. The reviewed digests also bind the manual issuer checks."""

import csv
import json
import time
from decimal import Decimal
from hashlib import sha256
from urllib.parse import parse_qs, urlsplit
from urllib.request import build_opener

from tsia.config import ROOT
from tsia.data.finmind import (
    END,
    OT,
    OT_EXITS,
    START,
    TW,
    cashflows,
    flows,
    quote,
    response,
)
from tsia.data.normalizer import day

APPROVED = (
    "calendar",
    "delist",
    "cash",
    *("five" + c for c in TW + OT),
    *("flow" + c for c in OT),
)
MANIFEST = ROOT / "configs/finmind_review.json"


def require(ok, what):
    if not ok:
        raise ValueError(what)


def checked_url(name, url):
    u = urlsplit(url)
    params = parse_qs(u.query, strict_parsing=True)
    require(
        (u.scheme, u.netloc, u.path, u.fragment)
        == ("https", "api.finmindtrade.com", "/api/v4/data", ""),
        "host",
    )
    expected = {
        "info": "Info",
        "calendar": "TradingDate",
        "delist": "Delisting",
        "cash": "CashFlowsStatement",
        "fs": "FinancialStatements",
    }.get(name)
    if not expected:
        require(
            name[-4:] in TW + OT and name[:-4] in ("flow", "five", "price"), "sample"
        )
        expected = (
            "InstitutionalInvestorsBuySell" if name.startswith("flow") else "Price"
        )
    wanted = {"dataset": ["TaiwanStock" + expected]}
    if name == "delist":
        wanted["start_date"] = ["2001-01-01"]
    elif name not in ("calendar", "info"):
        start = (
            START
            if name.startswith("five")
            else "2026-12-21"
            if name.startswith("flow")
            else "2026-01-01"
            if name == "fs"
            else "2025-01-01"
        )
        wanted.update(
            data_id=["2330" if name in ("cash", "fs") else name[-4:]],
            start_date=[start],
            end_date=[END],
        )
    require(params == wanted, "query")
    return url


def verified_samples(root, manifest, download=False):
    from tsia.data.sync import NoRedirect

    folder = root / "fincheck"
    if download:
        folder.mkdir(parents=True, exist_ok=True)
    result = {}
    for name, meta in manifest.items():
        url = checked_url(name, meta["url"])
        path = folder / (name + ".json")
        if download and not path.exists():
            time.sleep(2)
            with build_opener(NoRedirect).open(url, timeout=20) as reply:
                raw = reply.read(4_000_001)
            require(len(raw) <= 4_000_000, "limit")
            require(
                sha256(raw).hexdigest() == meta["sha256"],
                "new response requires review",
            )
            with path.open("xb") as f:
                f.write(raw)
        raw = path.read_bytes()
        require(sha256(raw).hexdigest() == meta["sha256"], "sample changed")
        result[name] = raw
    return result


def reconcile(root, raw):
    pins = json.loads((ROOT / "configs/finmind_official.json").read_bytes())
    for path, digest in pins.items():
        require(
            sha256((root / path).read_bytes()).hexdigest() == digest,
            "official sample changed",
        )

    def official(name, folder="audit"):
        return json.loads(
            (root / folder / (name + ".json")).read_bytes(), parse_float=Decimal
        )

    data = {key: response(value) for key, value in raw.items()}
    calendar = {r["date"] for r in data["calendar"]}
    require(len(calendar) == len(data["calendar"]), "calendar duplicates")
    for market in ("tw", "ot"):
        dates = {str(day(r["Date"])) for r in official(market + "index")}
        require(
            dates
            and dates == {dt for dt in calendar if min(dates) <= dt <= max(dates)},
            "index calendar",
        )
    with (root / "audit/calendar.csv").open(encoding="utf-8-sig", newline="") as f:
        schedule = list(csv.DictReader(f))
    require(
        schedule
        and all(
            (str(day(r["日期"])) in calendar) == ("交易日" in r["名稱"])
            for r in schedule
        ),
        "calendar exception",
    )
    print("calendar", len(calendar), "schedule checks", len(schedule))
    dates = {d for d in calendar if START <= d <= END}
    annual = {r["Code"]: r for r in official("twannual", "recheck")}
    monthly = {r["Code"]: r for r in official("twmonthly", "recheck")}
    with (root / "recheck/twstock.json").open(encoding="utf-8-sig", newline="") as f:
        daily = {r["證券代號"]: r for r in csv.DictReader(f)}
    for code in TW + OT:
        tw = code in TW
        m = "tw" if tw else "ot"
        rows = data["five" + code]
        values = {r["date"]: quote(r, code) for r in rows}
        require(len(rows) == len(values) and set(values) == dates, "calendar coverage")
        require(
            [r for r in rows if r["date"] >= "2025-01-01"] == data["price" + code],
            "overlap",
        )
        master = official(m + "master")
        (issuer,) = [
            r
            for r in master
            if r["公司代號" if tw else "SecuritiesCompanyCode"] == code
        ]
        require(
            str(day(issuer["上市日期" if tw else "DateOfListing"])) <= START, "listing"
        )
        (ref,) = [
            r
            for r in official(m + "price")
            if r["Code" if tw else "SecuritiesCompanyCode"] == code
        ]
        keys = (
            [
                "OpeningPrice",
                "HighestPrice",
                "LowestPrice",
                "ClosingPrice",
                "TradeVolume",
            ]
            if tw
            else ["Open", "High", "Low", "Close", "TradingShares"]
        )

        def compare(r, stamp, cols):
            v = values[str(day(stamp))]
            require(
                all(
                    Decimal(v[k]) == Decimal(r[col])
                    for k, col in zip(
                        ("open", "high", "low", "close", "volume"), cols, strict=True
                    )
                ),
                "OHLCV " + code,
            )

        compare(ref, ref["Date"], keys)
        if tw:
            compare(
                daily[code],
                daily[code]["日期"],
                ["開盤價", "最高價", "最低價", "收盤價", "成交股數"],
            )
            for prefix, b, vol in [
                ("2025", annual[code], "TradeVolume"),
                ("2026-11", monthly[code], "TradeVolumeB"),
            ]:
                valid = [
                    v
                    for d, v in values.items()
                    if d.startswith(prefix) and v["volume"] > 0
                ]
                require(
                    max(Decimal(v["high"]) for v in valid) == Decimal(b["HighestPrice"])
                    and min(Decimal(v["low"]) for v in valid)
                    == Decimal(b["LowestPrice"])
                    and sum(v["volume"] for v in valid) == int(b[vol]),
                    "range " + code,
                )
        print(
            "OHLCV",
            code,
            len(rows),
            "no quote",
            sum(v["close"] is None for v in values.values()),
        )
    for c in OT:
        (row,) = [
            r
            for r in official("otflow")
            if r["SecuritiesCompanyCode"] == c and str(day(r["Date"])) == END
        ]
        v = flows(data["flow" + c], c)[END]
        expected = {
            "Foreign Investors include Mainland Area Investors (Foreign Dealers excluded)-Difference": v[
                "Foreign_Investor"
            ],
            "ForeignDealers-Difference": v["Foreign_Dealer_Self"],
            "SecuritiesInvestmentTrustCompanies-Difference": v["Investment_Trust"],
            "Dealers-Difference": v["Dealer_self"] + v["Dealer_Hedging"],
            "TotalDifference": sum(v.values()),
        }
        require(all(int(row[k]) == val for k, val in expected.items()), "flow " + c)
    print("TPEx flow checked", len(OT), "TWSE flow blocked")
    exits = {(r["stock_id"], r["date"]) for r in data["delist"]}
    listed = {
        (r["Code"], str(day(r["DelistingDate"])))
        for r in official("twdelist", "recheck")
    }
    require(len(exits & listed) == 264, "delisting overlap")
    for c, d in OT_EXITS.items():
        require(
            (c, d) in exits - listed
            and any(r["stock_id"] == c and r["type"] == "tpex" for r in data["info"]),
            "exit",
        )
    print(
        "TWSE delist match",
        len(exits & listed),
        "unmatched",
        len(listed - exits),
        "TPEx notices",
        len(OT_EXITS),
    )
    print("cash YTD verified periods", len(list(cashflows(data["cash"]))))


def run_review(root, action):
    from tsia.data.store import connect, ingest

    manifest = json.loads(MANIFEST.read_bytes())
    raw = verified_samples(root, manifest, download=action == "fetch")
    reconcile(root, raw)
    if action == "import":
        with connect(root) as db:
            for name in APPROVED:
                status, count, errors = ingest(db, root, "fm_" + name, raw[name])
                print(name, status, count, errors)
                require(status in ("OK", "UNCHANGED"), "quarantine")
            print("S13 rows verified", verify_store(db, root))
    return 0


def audit_import(db, manifest):
    """Replay verified raw batches against the actual database before accepting the run."""
    from tsia.data.finmind import records

    feeds = {
        r[0]
        for r in db.execute(
            "select distinct feed from facts where source_id='S13' or starts_with(feed,'fm_')"
        ).fetchall()
    }
    require(feeds == {"fm_" + name for name in APPROVED}, "incomplete S13 batch")
    total = 0
    for name in APPROVED:
        key = "fm_" + name
        meta = manifest[name]
        capture = db.execute(
            """select min(first_seen_at) from ingestion_log where feed=? and source_id='S13' and raw_hash=? and status='OK'""",
            [key, meta["sha256"]],
        ).fetchone()[0]
        require(capture is not None, "source missing")
        saved = db.execute(
            "select source_record_id,instrument_id,asof_period_end,value,unit,currency,quality_status,missing_reason,revision_id,source_id,source_url,raw_hash,published_at,available_at,first_seen_at,ingested_at from facts where feed=?",
            [key],
        ).fetchall()
        by_id = {r[0]: r[1:] for r in saved}
        require(len(saved) == len(by_id), "unexpected revisions")
        for symbol, period, suffix, v, unit, currency in records(name, meta["raw"]):
            rid = f"{key}:{symbol}:{period}:{suffix}"
            require(rid in by_id, "missing row")
            row = by_id.pop(rid)
            missing = ",".join(k for k, x in v.items() if x is None or x == "") or None
            revision = sha256(
                json.dumps([v, unit, currency], sort_keys=True).encode()
            ).hexdigest()
            require(row[:2] == (symbol, period) and json.loads(row[2]) == v, "values")
            require(
                row[3:]
                == (
                    unit,
                    currency,
                    "MISSING" if missing else "OK",
                    missing,
                    revision,
                    "S13",
                    meta["url"],
                    meta["sha256"],
                    None,
                    capture,
                    capture,
                    row[-1],
                )
                and row[-1] >= capture,
                "lineage",
            )
            total += 1
        require(not by_id, "extra rows")
    return total


def verify_store(db, root):
    manifest = json.loads(MANIFEST.read_bytes())
    batches = {}
    for name in APPROVED:
        item = manifest[name]
        checked_url(name, item["url"])
        raw = (root / "raw" / ("fm_" + name) / item["sha256"]).read_bytes()
        require(sha256(raw).hexdigest() == item["sha256"], "raw digest")
        batches[name] = {**item, "raw": raw}
    return audit_import(db, batches)
