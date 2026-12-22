"""額外官方資料契約，保留財報口徑與事件狀態。"""

import calendar
from datetime import date
from decimal import Decimal

from tsia.data.normalizer import day, number


def statement(kind, r):
    year = int(r.get("年度", r.get("Year"))) + 1911
    quarter = int(r.get("季別", r.get("Season")))
    if quarter not in range(1, 5):
        raise ValueError("quarter")
    month = quarter * 3
    period = date(year, month, calendar.monthrange(year, month)[1])
    if period > day(r.get("出表日期", r.get("Date"))):
        raise ValueError("statement predates period")
    if kind.startswith("income"):
        # Financial institutions do not report a comparable industrial revenue line.
        sector = kind.removeprefix("income")
        label = {
            "fh": "淨收益",
            "basi": "利息淨收益",
            "mim": "收入",
            "bd": "收益",
            "ins": "營業收入",
        }[sector]
        return (
            period,
            {
                "reported_eps": number(r["基本每股盈餘（元）"]),
                "income_label": label,
                "reported_income": number(r[label]),
            },
            "TWD/share,thousand TWD",
        )
    suffix = "總額" if kind.removeprefix("balance") in ("basi", "fh", "mim") else "總計"
    values = {
        key: number(r[label + suffix])
        for key, label in [
            ("assets", "資產"),
            ("liabilities", "負債"),
            ("equity", "權益"),
        ]
    }
    if None not in values.values() and Decimal(values["assets"]) != Decimal(
        values["liabilities"]
    ) + Decimal(values["equity"]):
        raise ValueError("balance identity")
    values["capital"] = number(r["股本"])
    return period, values, "thousand TWD"


def action(tw, r):
    period = day(r["Date" if tw else "ExRrightsExDividendDate"])
    values = {
        "stage": "NOTICE",
        "event": r["Exdividend" if tw else "ExRrightsExDividend"],
        "cash_per_share": None
        if r["CashDividend"] == "尚未公告"
        else number(r["CashDividend"]),
        "stock_ratio": number(r["StockDividendRatio"]),
    }
    return period, values, "TWD/share,ratio"


def aggregate(kind, r):
    if kind == "monthly":
        ym = r["Month"]
        y, m = int(ym[:-2]) + 1911, int(ym[-2:])
        period = date(y, m, calendar.monthrange(y, m)[1])
    else:
        period = date(int(r["Year"]) + 1911, 12, 31)
    hi, lo, volume = (
        number(r[k])
        for k in (
            "HighestPrice",
            "LowestPrice",
            "TradeVolumeB" if kind == "monthly" else "TradeVolume",
        )
    )
    if (
        any(Decimal(v) <= 0 for v in (hi, lo) if v is not None)
        or (hi and lo and Decimal(hi) < Decimal(lo))
        or (volume and Decimal(volume) < 0)
    ):
        raise ValueError("range")
    return period, {"high": hi, "low": lo, "volume": volume}, "TWD/share,share"
