import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256

import pytest

from tsia.data import finmind as fm
from tsia.data import finmind_review as review
from tsia.data.history import session, universe
from tsia.data.store import connect, ingest, query


def demo(**overrides):
    return dict(
        dict(
            date="2025-01-03",
            stock_id="DEMOX",
            open=4,
            max=6,
            min=3,
            close=5,
            Trading_Volume=100,
            Trading_money=500,
            Trading_turnover=1,
        ),
        **overrides,
    )


@pytest.fixture
def db(tmp_path):
    with connect(tmp_path) as db:
        yield db


def bind(monkeypatch, tmp_path, name, rows):
    raw = json.dumps(dict(status=200, data=rows)).encode()
    path = tmp_path / "test.json"
    path.write_text(
        json.dumps(
            {
                name: dict(
                    url="https://example.invalid/DEMO", sha256=sha256(raw).hexdigest()
                )
            }
        )
    )
    monkeypatch.setattr(review, "MANIFEST", path)
    monkeypatch.setattr(review, "checked_url", lambda name, url: url)
    return raw


def test_unchanged_and_cutoff(db, tmp_path, monkeypatch):
    monkeypatch.setattr(fm, "TW", ("DEMOX",))
    monkeypatch.setattr(review, "APPROVED", ("fiveDEMOX",))
    zero = demo(
        date="2025-01-06",
        open=0,
        max=0,
        min=0,
        close=0,
        Trading_Volume=0,
        Trading_money=0,
        Trading_turnover=0,
    )
    raw = bind(monkeypatch, tmp_path, "fiveDEMOX", [demo(), zero])
    key = "fm_fiveDEMOX"
    assert ingest(db, tmp_path, key, raw) == ("OK", 2, 0)
    t = db.execute("select min(available_at) from facts").fetchone()[0]
    assert query(db, key, t - timedelta(microseconds=1)) == []
    rows = query(db, key, t)
    assert rows[0][1] == "S13" and rows[0][7] is None
    assert rows[0][8] == rows[0][9] == t
    assert rows[1][-2] == "MISSING"
    assert json.loads(rows[1][12])["close"] is None
    assert json.loads(rows[1][12])["volume"] == 0
    assert ingest(db, tmp_path, key, raw) == ("UNCHANGED", 0, 0)
    with pytest.raises(ValueError, match="not reviewed"):
        ingest(db, tmp_path, key, raw + b" ")
    assert db.execute("select count(*) from facts").fetchone()[0] == 2


@pytest.mark.parametrize(
    "patch",
    [
        dict(close=0),
        dict(min=7),
        dict(max=2),
        dict(Trading_Volume=0),
        dict(Trading_Volume=Decimal("2.1")),
        dict(open=None),
        dict(open=True),
        dict(close=Decimal("NaN")),
        dict(stock_id="DEMOY"),
        dict(date="2030-01-02"),
    ],
)
def test_invalid_quotes(monkeypatch, patch):
    monkeypatch.setattr(fm, "TW", ("DEMOX",))
    with pytest.raises(ValueError):
        fm.quote(demo(**patch), "DEMOX")


def test_restricted_inputs(db, tmp_path):
    for key in ("fm_flow2330", "fm_fs", "fm_info", "fm_price2330", "fm_fiveDEMO"):
        with pytest.raises(ValueError, match="not approved"):
            ingest(db, tmp_path, key, b"{}")
    for raw in [b'{"status":402,"data":[{}]}', b'{"status":200,"data":[]}']:
        with pytest.raises(ValueError):
            fm.response(raw)
    assert not (tmp_path / "raw").exists()


def test_manifest_urls():
    for name, r in json.loads(review.MANIFEST.read_bytes()).items():
        url = r["url"]
        assert review.checked_url(name, url) == url
        for bad in (
            url.replace("api.finmindtrade.com", "example.invalid"),
            url + "&token=DEMO",
            url.replace("https:", "http:"),
        ):
            with pytest.raises(ValueError):
                review.checked_url(name, bad)


def test_flow_independent_buckets():
    rows = [
        dict(stock_id="DEMOX", name=k, buy=3, sell=7, date=fm.END) for k in fm.GROUPS
    ]
    assert sum(fm.flows(rows, "DEMOX")[fm.END].values()) == -20
    for bad in [rows[:-1], rows + rows[:1], rows[:-1] + [rows[-1] | {"sell": -1}]]:
        with pytest.raises(ValueError):
            fm.flows(bad, "DEMOX")


def test_cash_reconciliation(monkeypatch):
    monkeypatch.setattr(fm, "CASH_CODE", "DEMOX")
    monkeypatch.setattr(fm, "CASH_DATES", ("2025-09-30",))
    values = dict(
        operating=6,
        investing=-2,
        financing=-1,
        fx=1,
        beginning=100,
        increase=4,
        ending=104,
    )
    rows = [
        dict(date="2025-09-30", stock_id="DEMOX", type=fm.CASH_FIELDS[k], value=v)
        for k, v in values.items()
    ]
    assert list(fm.cashflows(rows))[0][1]["basis"] == "YTD"
    with pytest.raises(ValueError):
        list(fm.cashflows(rows + rows[:1]))
    rows[-1]["value"] = 105
    with pytest.raises(ValueError):
        list(fm.cashflows(rows))


def test_schedule_not_trading(db, tmp_path, monkeypatch):
    raw = bind(monkeypatch, tmp_path, "calendar", [dict(date="2099-01-05")])
    assert ingest(db, tmp_path, "fm_calendar", raw)[0] == "OK"
    t = query(db, "fm_calendar", datetime.now(UTC))[0][9]
    assert session(db, "tw", date(2099, 1, 5), t) == "SCHEDULED"
    assert (
        session(db, "ot", date(2099, 1, 5), t - timedelta(microseconds=1))
        != "SCHEDULED"
    )


def test_only_verified_exits(db, tmp_path, monkeypatch):
    monkeypatch.setattr(fm, "OT_EXITS", {"DEMOX": "2025-01-03"})
    items = [
        dict(stock_id=c, date="2025-01-03", stock_name=c) for c in ["DEMOX", "DEMOY"]
    ]
    raw = bind(monkeypatch, tmp_path, "delist", items)
    base = [
        dict(
            Date="1140103",
            SecuritiesCompanyCode=c,
            CompanyName=c,
            SecuritiesIndustryCode="DEMO",
            DateOfListing="20200102",
        )
        for c in ("DEMOX", "DEMOY")
    ]
    ingest(db, tmp_path, "otmaster", json.dumps(base).encode())
    assert ingest(db, tmp_path, "fm_delist", raw) == ("OK", 1, 0)
    t = query(db, "fm_delist", datetime.now(UTC))[0][9]
    assert len(universe(db, "ot", date(2025, 1, 3), t - timedelta(microseconds=1))) == 2
    assert [r[0] for r in universe(db, "ot", date(2025, 1, 3), t)] == ["TPEX:DEMOY"]


@pytest.mark.parametrize(
    "change",
    [
        "value='{}'",
        "revision_id='changed'",
        "available_at=first_seen_at-interval '1 day'",
        "source_id='S01'",
        "currency='DEMO'",
    ],
)
def test_tampered_snapshot(db, tmp_path, monkeypatch, change):
    monkeypatch.setattr(fm, "TW", ("DEMOX",))
    monkeypatch.setattr(review, "APPROVED", ("fiveDEMOX",))
    raw = bind(monkeypatch, tmp_path, "fiveDEMOX", [demo()])
    ingest(db, tmp_path, "fm_fiveDEMOX", raw)
    assert review.verify_store(db, tmp_path) == 1
    db.execute("update facts set " + change)
    with pytest.raises(ValueError):
        review.verify_store(db, tmp_path)
