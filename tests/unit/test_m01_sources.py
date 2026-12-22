from urllib.error import URLError

import pytest

from tsia.data.normalizer import day, normalize
from tsia.data.sources import URLS
from tsia.data.sync import fetch


def test_retry_limit(monkeypatch):
    calls = []

    class Offline:
        def open(self, url, timeout):
            calls.append((url, timeout))
            raise URLError("offline")

    monkeypatch.setattr("tsia.data.sync.build_opener", lambda *a: Offline())
    monkeypatch.setattr("time.sleep", lambda *_: None)
    with pytest.raises(URLError):
        fetch("twprice")
    assert calls == [(URLS["twprice"], 20)] * 2


def test_tdcc():
    symbol, dt, level, data, units, _ = normalize(
        "tdcc",
        {
            "資料日期": "20250103",
            "證券代號": "DEMOA",
            "持股分級": "2",
            "人數": "3",
            "股數": "9000",
            "占集保庫存數比例%": "1.2",
        },
    )
    assert symbol == "TDCC:DEMOA" and level == "2" and data["shares"] == "9000"
    assert dt == day("1140103") and units == "share,percent,person"


def test_margin():
    _, dt, _, data, unit, _ = normalize(
        "twmargin",
        {"股票代號": "DEMOA", "融資今日餘額": "5", "融券今日餘額": ""},
        "MI_MARGN_ALL_20250102.csv",
    )
    assert dt == day("1140102") and unit == "trading_unit"
    assert data == {"margin": "5", "short": None}


def test_calendar():
    assert not normalize("calendar", {"日期": "1150101", "名稱": "DEMO 休市"})[3][
        "scheduled_open"
    ]
    assert normalize("calendar", {"日期": "1150102", "名稱": "DEMO 開始交易日"})[3][
        "scheduled_open"
    ]
