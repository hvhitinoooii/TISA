import json
from datetime import UTC, date, datetime, timedelta

import pytest

from tsia.data.history import resolve, session, universe, verify
from tsia.data.normalizer import day, normalize, number
from tsia.data.store import connect, ingest, query
from tsia.data.sync import run


@pytest.fixture
def db(tmp_path):
    with connect(tmp_path) as conn:
        yield conn


def demo(**updates):
    return dict(
        dict(
            Date="1140102",
            Code="DEMO001",
            OpeningPrice="5",
            HighestPrice="7",
            LowestPrice="4",
            ClosingPrice="6",
            TradeVolume="5",
        ),
        **updates,
    )


def payload(*rows):
    return json.dumps(rows).encode()


def test_revision(db, tmp_path):
    # DEMO, isolated from the research store
    raw = payload(demo())
    assert ingest(db, tmp_path, "twprice", raw) == ("OK", 1, 0)
    t = db.execute("select available_at from facts").fetchone()[0]
    assert not query(db, "twprice", t - timedelta(microseconds=1))
    assert query(db, "twprice", t)[0][5] == "TWSE:DEMO001"
    assert ingest(db, tmp_path, "twprice", raw)[0] == "UNCHANGED"
    assert ingest(db, tmp_path, "twprice", payload(demo(ClosingPrice="7")))[1] == 1
    assert json.loads(query(db, "twprice", t)[0][12])["close"] == "6"
    assert json.loads(query(db, "twprice", datetime.now(UTC))[0][12])["close"] == "7"
    assert ingest(db, tmp_path, "twprice", raw)[1] == 1
    assert db.execute("select count(*) from facts").fetchone() == (3,)
    verify(db, tmp_path)
    next((tmp_path / "raw/twprice").iterdir()).write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="hash"):
        verify(db, tmp_path)


def test_eps(db, tmp_path):
    record = {
        "出表日期": "1150110",
        "年度": "114",
        "季別": "3",
        "公司代號": "DEMOA",
        "基本每股盈餘（元）": "1",
        "營業收入": "5",
    }
    ingest(db, tmp_path, "twquarter", payload(record))
    t = db.execute("select available_at from facts").fetchone()[0]
    assert not query(db, "twquarter", datetime(2026, 1, 5, tzinfo=UTC))
    record["基本每股盈餘（元）"] = "-1"
    ingest(db, tmp_path, "twquarter", payload(record))
    assert json.loads(query(db, "twquarter", t)[0][12])["reported_eps"] == "1"
    assert (
        json.loads(query(db, "twquarter", datetime.now(UTC))[0][12])["reported_eps"]
        == "-1"
    )


@pytest.mark.parametrize(
    "raw",
    [
        payload(demo(), demo()),
        payload(demo(ClosingPrice="8")),
        payload(demo(Date="29990101")),
        payload(demo(TradeVolume="-1")),
        b"[]",
        b"not json",
        payload(demo(HighestPrice="NaN")),
    ],
)
def test_quarantine(db, tmp_path, raw):
    assert ingest(db, tmp_path, "twprice", raw)[0] == "QUARANTINE"
    assert not query(db, "twprice", datetime.now(UTC))
    assert db.execute("select count(*) from quality_issues").fetchone()[0] > 0


def test_missing(db, tmp_path):
    ingest(db, tmp_path, "twprice", payload(demo(ClosingPrice="--")))
    row = query(db, "twprice", datetime.now(UTC))[0]
    assert row[-2:] == ("MISSING", "close")
    assert json.loads(row[12])["close"] is None


def test_time(db):
    with pytest.raises(ValueError):
        query(db, "twprice", datetime(2026, 1, 1))
    assert day("114/01/02") == date(2025, 1, 2)
    assert session(db, "tw", date(2025, 1, 4), datetime.now(UTC)) == "WEEKEND"
    assert session(db, "ot", date(2025, 1, 2), datetime.now(UTC)) == "UNKNOWN"


def test_identity(db, tmp_path):
    record = {
        "出表日期": "1140102",
        "公司代號": "00DEMO",
        "公司名稱": "DEMO",
        "產業別": "demo",
        "上市日期": "20240101",
    }
    ingest(db, tmp_path, "twmaster", payload(record))
    members = universe(db, "tw", day("1140102"), datetime.now(UTC))
    assert resolve(members, "DEMO") == "TWSE:00DEMO"
    assert members[0][-1] == "NOT_EVALUABLE"
    assert not universe(db, "tw", day("1140101"), datetime.now(UTC))
    with pytest.raises(ValueError):
        resolve(members * 2, "DEMO")


def test_no_arbitrary_source():
    assert run(["ingest", "--source", "twflow"]) == 2
    assert run(["ingest", "--source", "https://example.invalid"]) == 2
    assert number("0") == "0" and number("--") is None
    with pytest.raises(ValueError, match="trade date"):
        normalize("twmargin", {"股票代號": "DEMO"})


def test_backfill(db, tmp_path):
    from hashlib import sha256

    from tsia.data.backfill import backfill
    from tsia.data.sources import URLS

    folder = tmp_path / "inbox/twprice"
    folder.mkdir(parents=True)

    def emit(raw, approved):
        (folder / "demo.raw").write_bytes(raw)
        (folder / "demo.json").write_text(
            json.dumps(
                dict(
                    source_url=URLS["twprice"],
                    sha256=sha256(raw).hexdigest(),
                    license_reviewed=approved,
                )
            )
        )

    emit(payload(demo()), False)
    with pytest.raises(ValueError, match="provenance"):
        backfill(db, tmp_path, "twprice")
    emit(payload(demo()), True)
    assert backfill(db, tmp_path, "twprice") == 1
    assert backfill(db, tmp_path, "twprice") == 0
    assert not query(db, "twprice", datetime(2025, 1, 3, tzinfo=UTC))
    emit(payload(demo(ClosingPrice="7")), True)
    with pytest.raises(ValueError, match="overlapping"):
        backfill(db, tmp_path, "twprice")
    (folder / "demo.raw").write_bytes(b"changed")
    with pytest.raises(ValueError, match="hash"):
        backfill(db, tmp_path, "twprice")


def test_tdcc_not_backdated(db, tmp_path):
    from tsia.data.history import freshness

    raw = "資料日期,證券代號,持股分級,人數,股數,占集保庫存數比例%\n20250103,DEMOA,1,1,5,2.5\n".encode()
    assert ingest(db, tmp_path, "tdcc", raw) == ("OK", 1, 0)
    assert not query(db, "tdcc", datetime(2025, 1, 4, tzinfo=UTC))
    assert (
        freshness("tdcc", date(2025, 1, 3), datetime(2025, 1, 13, 15, tzinfo=UTC))
        == "WITHIN_LIMIT"
    )
    assert (
        freshness("tdcc", date(2025, 1, 3), datetime(2025, 1, 13, 16, tzinfo=UTC))
        == "STALE"
    )


def test_bad_market(db, tmp_path):
    assert ingest(db, tmp_path, "otprice", payload(demo()))[0] == "QUARANTINE"


def test_audit_blocks_empty(monkeypatch, tmp_path):
    monkeypatch.setattr("tsia.data.sync.ROOT", tmp_path)
    assert run(["audit"]) == 1
