"""僅 DEMO 標的，無券商 SDK 或網路。"""

import runpy
from pathlib import Path
from unittest.mock import Mock

import pytest

review = runpy.run_path(
    str(Path(__file__).resolve().parents[2] / "scripts/fubon_review.py")
)
dates = review["DATES"]
symbols = tuple(f"DEMO{i}" for i in range(6))


def sample(symbol, kind):
    data = []
    for day in dates:
        if kind == "daily":
            row = dict(open=3, high=5, low=1, close=4, volume=1001)
        else:
            row = {g: dict(buy=9, sell=10, net=-1) for g in review["GROUPS"]}
            row["total"] = -3
        data.append(dict(date=day, **row))
    return dict(symbol=symbol, data=data)


@pytest.mark.parametrize(
    "field,value",
    [
        ("volume", 0),
        ("volume", True),
        ("volume", 1.5),
        ("open", 0),
        ("close", 6),
        ("low", None),
        ("date", dates[1]),
        ("date", "1999-01-01"),
    ],
)
def test_invalid(field, value):
    payload = sample("DEMO", "daily")
    payload["data"][0][field] = value
    with pytest.raises(ValueError):
        review["normalize"](payload, "DEMO", "daily")


def test_otc_basis():
    f = "Foreign Investors include Mainland Area Investors (Foreign Dealers excluded)"
    row = {
        f + "-Total Buy": "8",
        " " + f + "-Total Sell": "5",
        f + "-Difference": "3",
        "Foreign Dealers-Total Buy": "12",
        "Foreign Dealers-TotalSell": "2",
        "ForeignDealers-Difference": "10",
        "TotalDifference": "11",
        "Dealers -TotalSell": "100",
    }
    for g in ("SecuritiesInvestmentTrustCompanies", "Dealers"):
        row.update(
            {g + "-TotalBuy": "3", g + "-TotalSell": "4", g + "-Difference": "-1"}
        )
    assert review["otc"](row)["total"] == 1
    row["Dealers-TotalSell"] = "100"
    with pytest.raises(ValueError):
        review["otc"](row)


@pytest.mark.parametrize(
    "problem", ["none", "missing", "volume", "net", "error", "identity", "sum"]
)
def test_grid(monkeypatch, problem):
    compare = review["compare"]
    monkeypatch.setitem(compare.__globals__, "TW", symbols[:3])
    monkeypatch.setitem(compare.__globals__, "OT", symbols[3:])
    refs = {}
    for s in symbols:
        for d in dates:
            refs[s, "daily", d] = dict(open=3, high=5, low=1, close=4, volume=1001)
            refs[s, "institutional", d] = {
                g + "." + k: v
                for g in review["GROUPS"]
                for k, v in dict(buy=9, sell=10, net=-1).items()
            } | {"total": -3}
    if problem == "missing":
        del refs[symbols[-1], "daily", dates[-1]]

    def reply(kind, symbol):
        data = sample(symbol, kind)
        row = data["data"][0]
        if problem == "volume" and kind == "daily":
            row["volume"] = 1001000
        if problem == "net" and kind == "institutional":
            row["foreign"]["buy"] = 10
        if problem == "sum" and kind == "institutional":
            row["total"] = 0
        if problem == "identity":
            data["symbol"] = "DEMO_OTHER"
        if problem == "error":
            raise RuntimeError("DEMO_PRIVATE")
        return data

    stock = Mock()
    stock.historical.candles.side_effect = lambda **p: reply("daily", p["symbol"])
    stock.ownership.institutional_trades.side_effect = lambda **p: reply(
        "institutional", p["symbol"]
    )
    log = []
    assert compare(stock, refs, log.append) == (problem == "none")
    assert "DEMO_PRIVATE" not in str(log)
    assert len(stock.mock_calls) == 12
    if problem == "missing":
        assert log[-1] == "MATCHED 35/36"
