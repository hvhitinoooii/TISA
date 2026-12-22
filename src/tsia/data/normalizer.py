import calendar
import csv
import io
import json
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation


def day(value):
    s = str(value).strip().replace("/", "").replace("-", "")
    if len(s) == 7:
        s = str(int(s[:3]) + 1911) + s[3:]
    if not re.fullmatch(r"\d{8}", s):
        raise ValueError("date")
    return datetime.strptime(s, "%Y%m%d").date()


def number(value):
    s = str(value).strip().replace(",", "")
    if s in ("", "--", "---", "----", "N/A", "除權", "除息", "-", "暫停交易"):
        return None
    try:
        n = Decimal(s)
    except InvalidOperation:
        raise ValueError("number") from None
    if not n.is_finite():
        raise ValueError("finite")
    return str(n)


def rows(key, raw):
    if key in ("tdcc", "calendar", "twmargin", "twstock"):
        return csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    data = json.loads(raw)
    if not isinstance(data, list):
        raise ValueError("schema")
    return data


def normalize(key, r, filename=""):
    tw = key.startswith("tw")
    market = "TWSE" if tw else "TPEX"
    kind = key[2:]
    suffix = ""
    currency = None
    if key == "tdcc":
        suffix = r["持股分級"].strip()
        return (
            "TDCC:" + r["證券代號"].strip(),
            day(r["資料日期"]),
            suffix,
            {
                "shares": number(r["股數"]),
                "percent": number(r["占集保庫存數比例%"]),
                "holders": number(r["人數"]),
            },
            "share,percent,person",
            None,
        )
    if key == "calendar":
        return (
            "TWSE:CALENDAR",
            day(r["日期"]),
            "",
            {"name": r["名稱"], "scheduled_open": "交易日" in r["名稱"]},
            "schedule",
            None,
        )
    if kind == "trades":
        price = number(r["TAIEX" if tw else "TPExIndex"])
        volume = number(r["TradeVolume"])
        if (
            price is None
            or Decimal(price) <= 0
            or volume is None
            or Decimal(volume) <= 0
        ):
            raise ValueError("invalid session")
        return (
            market + ":MARKET",
            day(r["Date"]),
            "",
            {"close": price, "volume": volume},
            "point,share",
            None,
        )
    if key == "twstock":
        return normalize(
            "twprice",
            dict(
                Date=r["日期"],
                Code=r["證券代號"],
                OpeningPrice=r["開盤價"],
                HighestPrice=r["最高價"],
                LowestPrice=r["最低價"],
                ClosingPrice=r["收盤價"],
                TradeVolume=r["成交股數"],
            ),
        )
    code = next(
        (
            r[c].strip()
            for c in ("Code", "SecuritiesCompanyCode", "公司代號", "股票代號")
            if c in r
        ),
        "INDEX" if kind == "index" else "",
    )
    if not re.fullmatch("[A-Za-z0-9]+", code):
        raise ValueError("code")
    from tsia.data.extended import action, aggregate, statement

    if key == "twdelist":
        return (
            "TWSE:" + code,
            day(r["DelistingDate"]),
            "",
            {"name": r["Company"].strip(), "status": "DELISTED"},
            "identity",
            None,
        )
    if kind.startswith(("income", "balance")):
        period, values, unit = statement(kind, r)
        return market + ":" + code, period, "", values, unit, "TWD"
    if kind == "rights":
        period, values, unit = action(tw, r)
        return market + ":" + code, period, "", values, unit, "TWD"
    if kind in ("monthly", "annual"):
        period, values, unit = aggregate(kind, r)
        return market + ":" + code, period, "", values, unit, "TWD"
    stamp = r.get("Date", r.get("出表日期"))
    if key == "twmargin":
        match = re.search(r"MI_MARGN_ALL_(\d{8})\.csv", filename)
        if not match:
            raise ValueError("missing trade date")
        stamp = match[1]
    period = day(stamp)

    def fields(names, labels):
        return {
            label: number(r[name]) for label, name in zip(labels, names, strict=True)
        }

    if kind in ("price", "index"):
        names = ["Open", "High", "Low", "Close"]
        if tw:
            names = [
                x + ("Price" if kind == "price" else "Index")
                for x in ("Opening", "Highest", "Lowest", "Closing")
            ]
        values = fields(names, ["open", "high", "low", "close"])
        prices = [Decimal(v) for v in values.values() if v is not None]
        if any(p <= 0 for p in prices) or (
            len(prices) == 4 and (prices[1] != max(prices) or prices[2] != min(prices))
        ):
            raise ValueError("OHLC")
        unit = "point"
        if kind == "price":
            values["volume"] = number(r["TradeVolume" if tw else "TradingShares"])
            if values["volume"] is not None and Decimal(values["volume"]) < 0:
                raise ValueError("volume")
            unit, currency = "TWD/share,share", "TWD"
    elif kind == "master":
        values = {
            "name": r["公司名稱" if tw else "CompanyName"],
            "industry": r["產業別" if tw else "SecuritiesIndustryCode"],
            "listed": day(r["上市日期" if tw else "DateOfListing"]).isoformat(),
        }
        unit = "identity"
    elif kind == "margin":
        values = fields(
            ["融資今日餘額", "融券今日餘額"]
            if tw
            else ["MarginPurchaseBalance", "ShortSaleBalance"],
            ["margin", "short"],
        )
        unit = "trading_unit"
    elif kind == "pe":
        values = fields(
            ["PEratio", "PBratio", "DividendYield"]
            if tw
            else ["PriceEarningRatio", "PriceBookRatio", "YieldRatio"],
            ["pe", "pb", "yield_pct"],
        )
        unit = "multiple,multiple,percent"
    elif kind == "flow":
        values = fields(
            [
                "Foreign Investors include Mainland Area Investors (Foreign Dealers excluded)-Difference",
                "SecuritiesInvestmentTrustCompanies-Difference",
                "Dealers-Difference",
                "TotalDifference",
            ],
            ["foreign_ex_dealers", "trust", "dealers", "total"],
        )
        unit = "share"
    elif kind in ("revenue", "quarter"):
        if kind == "revenue":
            ym = r["資料年月"]
            year, month = int(ym[:-2]) + 1911, int(ym[-2:])
            values = {"revenue": number(r["營業收入-當月營收"])}
            unit = "thousand TWD"
        else:
            year = int(r["年度" if tw else "Year"]) + 1911
            month = int(r["季別" if tw else "Season"]) * 3
            values = {
                "reported_eps": number(r["基本每股盈餘（元）"]),
                "reported_revenue": number(r["營業收入"]),
            }
            unit = "TWD/share,thousand TWD"
        period = date(year, month, calendar.monthrange(year, month)[1])
        if period > day(stamp):
            raise ValueError("statement predates period")
        currency = "TWD"
    elif kind == "event":
        period = day(r["發言日期"])
        suffix = r["發言時間"].zfill(6)
        datetime.strptime(suffix, "%H%M%S")
        values = {
            "subject": r["主旨 " if tw else "主旨"].strip(),
            "event_date": r["事實發生日"],
            "speech_time": suffix,
        }
        unit = "text"
    else:
        raise ValueError("source")
    return market + ":" + code, period, suffix, values, unit, currency
