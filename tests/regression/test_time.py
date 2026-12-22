from datetime import UTC, datetime, timedelta

from tsia.reporting.demo import FIXTURE, build


def test_boundary():
    fact = build(FIXTURE.read_bytes()).samples[0].fact
    t = datetime(2026, 1, 5, 9, tzinfo=UTC)
    assert fact.available_at == t
    assert not fact.visible(t - timedelta(microseconds=1))
    assert fact.visible(t)
    assert fact.visible(t + timedelta(microseconds=1))


def test_future_period():
    import json

    import pytest

    obj = json.loads(FIXTURE.read_bytes())
    obj["asof_period_end"] = "2027-01-05"
    with pytest.raises(ValueError, match="period"):
        build(json.dumps(obj).encode())
