"""Read local samples from documented official APIs only. Never export quotes."""

import csv
import json
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "storage"


def sample(key):
    return json.loads((ROOT / "recheck" / f"{key}.json").read_bytes())


def table(key):
    with (ROOT / "recheck" / key).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def equal(a, b, label):
    if not a or a != b:
        raise ValueError(label)
    print(label, len(a), "PASS")


def issuer(row):
    return (
        row.get("公司代號", row.get("SecuritiesCompanyCode")),
        row.get("年度", row.get("Year")),
        row.get("季別", row.get("Season")),
    )


def main():
    manifest = json.loads((ROOT.parent / "docs/M01_EVIDENCE.json").read_bytes())
    for filename, meta in manifest.items():
        if sha256((ROOT / filename).read_bytes()).hexdigest() != meta["sha256"]:
            raise ValueError("sample hash " + filename)
    print("local hashes", len(manifest), "PASS")
    equal(
        {
            (r["Code"], r["DelistingDate"].replace("/", ""), r["Company"].strip())
            for r in sample("twdelist")
        },
        {
            (r["上市編號"], r["終止上市日期"], r["公司名稱"].strip())
            for r in table("delistcsv.json")
        },
        "delist",
    )
    prices = {(r["證券代號"], r["日期"]): r["收盤價"] for r in table("twstock.json")}
    refs = {(r["股票代號"], r["日期"]): r["收盤價"] for r in table("avg.csv")}
    outside = prices.keys() - refs.keys()
    if any(prices[k] for k in outside):
        raise ValueError("unmatched nonempty close")
    print(
        "tw unmatched null",
        len(outside),
        "reference only",
        len(refs.keys() - prices.keys()),
    )
    shared = prices.keys() & refs.keys()
    equal(
        {k: prices[k] for k in shared}, {k: refs[k] for k in shared}, "tw matched keys"
    )
    print("tw nonempty close", sum(bool(prices[k]) for k in shared))
    codes = {"6488", "8069", "5347"}
    equal(
        {
            (r["SecuritiesCompanyCode"], r["Date"], r["Close"])
            for r in sample("otprice")
            if r["SecuritiesCompanyCode"] in codes
        },
        {
            (r["代號"], r["資料日期"], r["收盤"])
            for r in table("otstock.json")
            if r["代號"] in codes
        },
        "ot close",
    )
    if {r["代號"] for r in table("otstock.json") if r["代號"] in codes} != codes:
        raise ValueError("missing sampled code")
    for market in ["tw", "ot"]:
        trades = sample(market + "trades")
        indices = json.loads((ROOT / "audit" / f"{market}index.json").read_bytes())
        equal(
            {
                (
                    int(r["Date"]) + 19110000,
                    Decimal(r["TAIEX" if market == "tw" else "TPExIndex"]),
                )
                for r in trades
            },
            {
                (
                    int(r["Date"]) + (19110000 if market == "tw" else 0),
                    Decimal(r["ClosingIndex" if market == "tw" else "Close"]),
                )
                for r in indices
            },
            market + " sessions",
        )
        eps = {
            issuer(r): Decimal(
                r["基本每股盈餘(元)" if market == "tw" else "基本每股盈餘"]
            )
            for r in sample(market + "eps")
        }
        reported = {}
        for sector in ("ci", "bd", "basi", "fh", "ins", "mim"):
            balances = sample(market + "balance" + sector)
            income = sample(market + "income" + sector)
            if not any(issuer(r)[0] for r in balances + income):
                print(market, sector, "NO_DATA")
                continue
            equal(
                {issuer(r) for r in balances},
                {issuer(r) for r in income},
                market + sector,
            )
            if len({issuer(r) for r in balances}) != len(balances):
                raise ValueError("duplicate balance")
            for r in income:
                if issuer(r) in reported:
                    raise ValueError("duplicate issuer")
                reported[issuer(r)] = Decimal(r["基本每股盈餘（元）"])
            for r in balances:
                assets, debts, equity = [
                    Decimal(next(r[k] for k in r if k.startswith(label)))
                    for label in ["資產總", "負債總", "權益總"]
                ]
                if assets != debts + equity:
                    raise ValueError("balance")
        equal(reported, eps, market + " EPS")


if __name__ == "__main__":
    main()
