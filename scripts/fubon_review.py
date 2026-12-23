"""固定官方樣本的記憶體對帳，不提供下載、保存或入庫功能。"""

import csv
import hashlib
import io
import json
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TW = ("2330", "2317", "2454")
OT = ("6488", "8069", "5347")
DATES = ("2026-12-21", "2026-12-22", "2026-12-23")
OHLCV = ("open", "high", "low", "close", "volume")
GROUPS = ("foreign", "trust", "dealer")
KINDS = ("daily", "institutional")


def number(x):
    if isinstance(x, bool) or x is None:
        raise ValueError("missing")
    n = Decimal(str(x))
    if not n.is_finite():
        raise ValueError("nonfinite")
    return n


def shares(x):
    n = number(x)
    if n != int(n):
        raise ValueError("unit")
    return int(n)


def prices(values):
    o, h, low, c, v = map(number, values)
    if not (0 < low <= o <= h and low <= c <= h and shares(v) > 0):
        raise ValueError("OHLCV")
    return dict(zip(OHLCV, (o, h, low, c, v), strict=True))


def flows(groups, total):
    out = {}
    for name, triple in zip(GROUPS, groups, strict=True):
        b, s, n = map(shares, triple)
        if min(b, s) < 0 or b - s != n:
            raise ValueError("net")
        out.update(
            {
                name + "." + k: v
                for k, v in zip(("buy", "sell", "net"), (b, s, n), strict=True)
            }
        )
    if sum(out[g + ".net"] for g in GROUPS) != shares(total):
        raise ValueError("total")
    out["total"] = shares(total)
    return out


def otc(row):
    f = "Foreign Investors include Mainland Area Investors (Foreign Dealers excluded)"
    groups = [
        [row[f + "-Total Buy"], row[" " + f + "-Total Sell"], row[f + "-Difference"]]
    ]
    for g in ("SecuritiesInvestmentTrustCompanies", "Dealers"):
        groups.append(
            [row[g + "-" + key] for key in ("TotalBuy", "TotalSell", "Difference")]
        )
    foreign_dealer = shares(row["ForeignDealers-Difference"])
    if (
        shares(row["Foreign Dealers-Total Buy"])
        - shares(row["Foreign Dealers-TotalSell"])
        != foreign_dealer
    ):
        raise ValueError("foreign dealer")
    return flows(groups, shares(row["TotalDifference"]) - foreign_dealer)


def references():
    manifest = json.loads((ROOT / "configs/fubon_review_hashes.json").read_bytes())
    out = {}
    for path, digest in manifest.items():
        raw = (ROOT / "storage" / path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("reference version")
        feed = Path(path).stem
        universe = TW if feed.startswith("tw") else OT
        kind = "institutional" if feed == "otflow" else "daily"
        if feed == "twstock":
            rows = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
            code, date = "證券代號", "日期"
            cols = ("開盤價", "最高價", "最低價", "收盤價", "成交股數")
        else:
            rows = json.loads(raw)
            code, date = (
                ("Code" if feed == "twprice" else "SecuritiesCompanyCode"),
                "Date",
            )
            cols = (
                (
                    "OpeningPrice",
                    "HighestPrice",
                    "LowestPrice",
                    "ClosingPrice",
                    "TradeVolume",
                )
                if feed == "twprice"
                else ("Open", "High", "Low", "Close", "TradingShares")
            )
        seen = set()
        for row in rows:
            symbol = row[code]
            if symbol not in universe:
                continue
            if symbol in seen:
                raise ValueError("duplicate")
            seen.add(symbol)
            day = {"1151221": DATES[0], "1151222": DATES[1], "1151223": DATES[2]}[
                row[date]
            ]
            key = (symbol, kind, day)
            values = otc(row) if feed == "otflow" else prices([row[k] for k in cols])
            if out.setdefault(key, values) != values:
                raise ValueError("official conflict")
        if seen != set(universe):
            raise ValueError("reference coverage")
    return out


def normalize(payload, symbol, kind):
    if (
        payload["symbol"] != symbol
        or not isinstance(payload["data"], list)
        or kind not in KINDS
    ):
        raise ValueError("identity")
    out = {}
    for row in payload["data"]:
        day = row["date"]
        if day not in DATES or day in out:
            raise ValueError("date")
        if kind == "daily":
            out[day] = prices([row[k] for k in OHLCV])
        else:
            out[day] = flows(
                [[row[g][k] for k in ("buy", "sell", "net")] for g in GROUPS],
                row["total"],
            )
    if set(out) != set(DATES):
        raise ValueError("coverage")
    return out


def compare(stock, refs, record):
    matched = 0
    for symbol in TW + OT:
        params = {"symbol": symbol, "from": DATES[0], "to": DATES[-1]}
        for kind in KINDS:
            try:
                payload = (
                    stock.historical.candles(**params, timeframe="D", adjusted="false")
                    if kind == "daily"
                    else stock.ownership.institutional_trades(**params)
                )
                rows = normalize(payload, symbol, kind)
            except Exception:
                record(f"{symbol} {kind} ERROR")
                continue
            for day, row in rows.items():
                ref = refs.get((symbol, kind, day))
                if ref is None:
                    status = "NO_REFERENCE"
                elif row == ref:
                    status = "MATCH"
                    matched += 1
                else:
                    status = "MISMATCH " + ",".join(
                        k for k in row if row[k] != ref.get(k)
                    )
                record(f"{symbol} {kind} {day} {status}")
    record(f"MATCHED {matched}/36")
    return matched == 36


if __name__ == "__main__":
    refs = references()
    for codes in (TW, OT):
        for kind in KINDS:
            print(
                codes,
                kind,
                sum((s, kind, d) in refs for s in codes for d in DATES),
                "/9",
            )
