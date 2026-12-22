import json

import pytest

from tsia.config import ROOT, load, validate
from tsia.reporting.demo import FIXTURE, build


@pytest.mark.parametrize(
    "patch",
    [
        dict(value=0),
        dict(value=-1),
        dict(value=float("nan")),
        dict(value=float("inf")),
        dict(value=None),
        dict(missing_reason="bad"),
        dict(unit="point"),
        dict(instrument_id="TWSE:0000"),
        dict(source_record_id="B"),
    ],
)
def test_bad_stock(patch):
    obj = json.loads(FIXTURE.read_bytes())
    obj["records"][1].update(patch)
    with pytest.raises(ValueError):
        build(json.dumps(obj).encode())


@pytest.mark.parametrize(
    "patch",
    [
        dict(data_mode="REAL"),
        dict(source_id="S01"),
        dict(revision_id=" "),
        dict(available_at="2026-01-05T16:59:59+08:00"),
        dict(first_seen_at="2026-01-05T17:00:00"),
        dict(published_at="2026-01-10T00:00:00Z"),
        dict(analysis_asof="2026-01-05T08:59:59Z"),
        dict(ingested_at="2026-01-05T08:00:00Z"),
    ],
)
def test_bad_batch(patch):
    obj = json.loads(FIXTURE.read_bytes())
    obj.update(patch)
    with pytest.raises(ValueError):
        build(json.dumps(obj).encode())


def test_duplicate():
    obj = json.loads(FIXTURE.read_bytes())
    obj["records"][1] = obj["records"][2]
    with pytest.raises(ValueError, match="universe"):
        build(json.dumps(obj).encode())


@pytest.mark.parametrize(
    "group",
    ["SHORT", "MEDIUM", "LONG", "ULTRA_SHORT", "earnings_weights", "multiple_weights"],
)
def test_weight_groups(group):
    c = load()
    weights = (
        c["davis"][group]
        if group.endswith("weights")
        else c["horizons"][group]["weights"]
    )
    assert sum(weights.values()) == 100
    weights[next(iter(weights))] += 1
    with pytest.raises(ValueError, match="weights"):
        validate(c, [])


@pytest.mark.parametrize(
    "key",
    [
        "real_order_execution_enabled",
        "probability_output_enabled",
        "intraday_enabled",
        "llm_provider",
        "registry",
    ],
)
def test_disabled(key):
    c = load()
    sources = json.loads((ROOT / "configs/data_sources.json").read_bytes())
    if key == "registry":
        sources[0]["enabled"] = True
    else:
        c[key] = True
    with pytest.raises(ValueError):
        validate(c, sources)
