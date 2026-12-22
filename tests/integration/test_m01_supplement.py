import json
from datetime import UTC, date, datetime, timedelta

import pytest

from tsia.data.history import session, universe
from tsia.data.normalizer import normalize
from tsia.data.store import connect, ingest, query


@pytest.fixture
def db(tmp_path):
    with connect(tmp_path) as db:
        yield db


def batch(**row):
    return json.dumps([row]).encode()


def test_delisted_does_not_survive(db, tmp_path):
    for stamp in ["1140102", "1140103"]:
        ingest(
            db,
            tmp_path,
            "twmaster",
            batch(
                出表日期=stamp,
                公司代號="DEMOX",
                公司名稱="DEMO",
                產業別="DEMO",
                上市日期="20240101",
            ),
        )
    ingest(
        db,
        tmp_path,
        "twdelist",
        batch(DelistingDate="114/01/03", Code="DEMOX", Company="DEMO"),
    )
    now = datetime.now(UTC)
    before = query(db, "twdelist", now)[0][9] - timedelta(microseconds=1)
    assert universe(db, "tw", date(2025, 1, 2), now)
    assert universe(db, "tw", date(2025, 1, 3), before)
    assert not universe(db, "tw", date(2025, 1, 3), now)
    ingest(
        db,
        tmp_path,
        "twmaster",
        batch(
            出表日期="1140106",
            公司代號="DEMOX",
            公司名稱="DEMO2",
            產業別="DEMO",
            上市日期="20250106",
        ),
    )
    assert universe(db, "tw", date(2025, 1, 6), datetime.now(UTC))[0][1] == "DEMO2"


def test_calendar_conflict(db, tmp_path):
    ingest(db, tmp_path, "calendar", "名稱,日期\nDEMO休市,1140102\n".encode())
    d = date(2025, 1, 2)
    assert session(db, "tw", d, datetime.now(UTC)) == "CLOSED"
    ingest(db, tmp_path, "twtrades", batch(Date="1140102", TradeVolume="10", TAIEX="4"))
    assert session(db, "tw", d, datetime.now(UTC)) == "CONFLICT"


def test_notice_not_realized(db, tmp_path):
    raw = batch(
        Code="DEMOX",
        Date="20990101",
        CashDividend="",
        StockDividendRatio="0.10",
        Exdividend="權",
    )
    assert ingest(db, tmp_path, "twrights", raw)[0] == "OK"
    row = query(db, "twrights", datetime.now(UTC))[0]
    assert json.loads(row[12])["stage"] == "NOTICE"
    assert row[-1] == "cash_per_share"
    assert not query(db, "twrights", row[9] - timedelta(microseconds=1))
    assert (
        ingest(
            db,
            tmp_path,
            "twdelist",
            batch(DelistingDate="20990101", Code="DEMOX", Company="DEMO"),
        )[0]
        == "QUARANTINE"
    )


def test_balance(db, tmp_path):
    row = dict(
        出表日期="1140515",
        年度="114",
        季別="1",
        公司代號="DEMO",
        資產總計="7",
        負債總計="3",
        權益總計="4",
        股本="2",
    )
    assert ingest(db, tmp_path, "twbalanceci", batch(**row))[0] == "OK"
    row["權益總計"] = "5"
    assert ingest(db, tmp_path, "twbalanceci", batch(**row))[0] == "QUARANTINE"
    row.update(權益總計="4", 出表日期="1140228")
    assert ingest(db, tmp_path, "twbalanceci", batch(**row))[0] == "QUARANTINE"
    assert len(query(db, "twbalanceci", datetime.now(UTC))) == 1


def test_industry_basis():
    data = normalize(
        "twincomebasi",
        {
            "年度": "114",
            "季別": "2",
            "公司代號": "DEMO",
            "出表日期": "1140901",
            "基本每股盈餘（元）": "-1",
            "利息淨收益": "2",
        },
    )
    assert data[1] == date(2025, 6, 30)
    assert data[3]["reported_eps"] == "-1"
    assert "reported_revenue" not in data[3]


def test_aggregate_is_not_daily():
    v = normalize(
        "twmonthly",
        dict(
            Month="11302",
            Code="DEMO",
            HighestPrice="4",
            LowestPrice="1",
            TradeVolumeB="6",
        ),
    )
    assert v[1] == date(2024, 2, 29) and "close" not in v[3]
    with pytest.raises(ValueError):
        normalize(
            "twannual",
            dict(
                Year="113",
                Code="DEMO",
                HighestPrice="1",
                LowestPrice="2",
                TradeVolume="6",
            ),
        )


def test_primary_and_csv_are_date_bound(db, tmp_path):
    from tsia.data.history import verify

    ingest(
        db,
        tmp_path,
        "twmaster",
        batch(
            出表日期="1140102",
            公司代號="DEMOX",
            公司名稱="DEMO",
            產業別="DEMO",
            上市日期="20240101",
        ),
    )
    raw = "日期,證券代號,開盤價,最高價,最低價,收盤價,成交股數\n1140102,DEMOX,3,5,1,4,7\n".encode()
    ingest(db, tmp_path, "twstock", raw)
    day = date(2025, 1, 2)
    assert universe(db, "tw", day, datetime.now(UTC))[0][-1] == "OK"
    ingest(
        db,
        tmp_path,
        "twprice",
        batch(
            Date="1140102",
            Code="DEMOX",
            OpeningPrice="3",
            HighestPrice="5",
            LowestPrice="1",
            ClosingPrice="3",
            TradeVolume="7",
        ),
    )
    with pytest.raises(ValueError, match="conflicting"):
        verify(db, tmp_path)
    assert universe(db, "tw", day, datetime.now(UTC))[0][-1] == "CONFLICT"


def test_wrong_quarter_stamp(db, tmp_path):
    raw = batch(
        出表日期="1140101",
        公司代號="DEMOX",
        年度="114",
        季別="2",
        營業收入="1",
        **{"基本每股盈餘（元）": "1"},
    )
    assert ingest(db, tmp_path, "twquarter", raw)[0] == "QUARANTINE"
