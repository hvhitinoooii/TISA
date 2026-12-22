"""FinMind S13. Only individually reconciled, non-commercial local samples."""

import json
from datetime import date
from decimal import Decimal

TW = ("2330", "2317", "2454")
OT = ("6488", "8069", "5347")
START = "2021-12-22"
END = "2026-12-22"
OT_EXITS = {"4987": "2026-05-29", "6287": "2025-06-23", "6747": "2025-12-04"}
CASH_CODE = "2330"
CASH_DATES = ("2025-09-30", "2025-12-31", "2026-09-30")
CASH_FIELDS = {
    "operating": "CashFlowsFromOperatingActivities",
    "investing": "CashProvidedByInvestingActivities",
    "financing": "CashFlowsProvidedFromFinancingActivities",
    "fx": "EffectOfExchangeRateChangesOnCashAndCashEquivalents",
    "beginning": "CashBalancesBeginningOfPeriod",
    "increase": "CashBalancesIncrease",
    "ending": "CashBalancesEndOfPeriod",
}
GROUPS = {
    "Foreign_Investor",
    "Foreign_Dealer_Self",
    "Investment_Trust",
    "Dealer_self",
    "Dealer_Hedging",
}


def response(raw):
    obj = json.loads(raw, parse_float=Decimal)
    if (
        obj.get("status") != 200
        or not isinstance(obj.get("data"), list)
        or not obj["data"]
    ):
        raise ValueError("FinMind empty or unavailable")
    return obj["data"]


def numeric(value):
    if type(value) not in (int, Decimal) or not Decimal(value).is_finite():
        raise ValueError("invalid number")
    return Decimal(value)


def shares(value):
    n = numeric(value)
    if n < 0 or n != int(n):
        raise ValueError("invalid shares")
    return int(n)


def quote(row, code):
    if (
        row["stock_id"] != code
        or code not in TW + OT
        or not START <= row["date"] <= END
    ):
        raise ValueError("instrument or window")
    opening, high, low, close = [
        numeric(row[k]) for k in ("open", "max", "min", "close")
    ]
    volume = shares(row["Trading_Volume"])
    if (
        not volume
        and not any((opening, high, low, close))
        and shares(row["Trading_money"]) == shares(row["Trading_turnover"]) == 0
    ):
        return dict(
            open=None,
            high=None,
            low=None,
            close=None,
            volume=0,
            status="ZERO_VOLUME_NO_QUOTE",
        )
    if not volume or not 0 < low <= min(opening, close) <= max(opening, close) <= high:
        raise ValueError("invalid OHLCV")
    return dict(
        open=str(opening), high=str(high), low=str(low), close=str(close), volume=volume
    )


def flows(rows, code):
    groups = {}
    for r in rows:
        if r["stock_id"] != code or r["date"] not in ("2026-12-21", END):
            raise ValueError("flow identity")
        daily = groups.setdefault(r["date"], {})
        if r["name"] in daily:
            raise ValueError("duplicate flow")
        daily[r["name"]] = shares(r["buy"]) - shares(r["sell"])
    if not groups or any(set(d) != GROUPS for d in groups.values()):
        raise ValueError("flow components")
    return groups


def cashflows(rows):
    out = {}
    for r in rows:
        if r["stock_id"] != CASH_CODE:
            raise ValueError("issuer")
        if r["date"] not in CASH_DATES or r["type"] not in CASH_FIELDS.values():
            continue
        group = out.setdefault(r["date"], {})
        if r["type"] in group:
            raise ValueError("duplicate cash item")
        group[r["type"]] = numeric(r["value"])
    if set(out) != set(CASH_DATES):
        raise ValueError("missing cash period")
    for dt, g in out.items():
        v = {k: g[name] for k, name in CASH_FIELDS.items()}
        if (
            sum(v[k] for k in ("operating", "investing", "financing", "fx"))
            != v["increase"]
            or v["beginning"] + v["increase"] != v["ending"]
        ):
            raise ValueError("cash reconciliation")
        yield dt, {**{k: str(n) for k, n in v.items()}, "basis": "YTD"}


def records(name, raw):
    data = response(raw)
    if name.startswith("five"):
        code = name[4:]
        for r in data:
            v = quote(r, code)
            yield (
                ("TWSE:" if code in TW else "TPEX:") + code,
                date.fromisoformat(r["date"]),
                "",
                v,
                "TWD/share,share",
                "TWD",
            )
    elif name == "calendar":
        for r in data:
            dt = date.fromisoformat(r["date"])
            yield (
                "TW:CALENDAR",
                dt,
                "",
                {"status": "PROVIDER_SCHEDULE"},
                "schedule",
                None,
            )
    elif name == "delist":
        for r in data:
            if OT_EXITS.get(r["stock_id"]) == r["date"]:
                yield (
                    "TPEX:" + r["stock_id"],
                    date.fromisoformat(r["date"]),
                    "",
                    {"name": r["stock_name"], "status": "DELISTED"},
                    "identity",
                    None,
                )
    elif name.startswith("flow") and name[4:] in OT:
        v = flows(data, name[4:])[END]
        yield "TPEX:" + name[4:], date.fromisoformat(END), "", v, "share", None
    elif name == "cash":
        for dt, values in cashflows(data):
            yield "TWSE:" + CASH_CODE, date.fromisoformat(dt), "", values, "TWD", "TWD"
    else:
        raise ValueError("unverified source")
