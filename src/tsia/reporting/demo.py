import json
from hashlib import sha256
from pathlib import Path

from tsia.config import DAYS, ROOT, load
from tsia.domain.models import Fact, Horizon, Report, Sample

FIXTURE = ROOT / "tests/fixtures/demo.json"


def build(raw: bytes):
    config = load()
    meta = json.loads(raw)
    rows = meta.pop("records")
    asof = meta.pop("analysis_asof")
    digest = sha256(raw).hexdigest()
    settings = sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()
    manifest = dict(
        raw_hash=digest, config_hash=settings, package="0.0.1", model_version="none"
    )
    run_id = sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()[:24]
    horizons = tuple(
        Horizon(
            horizon=h,
            forecast_trading_days=config["horizons"][h]["fixed_backtest_trading_days"],
        )
        for h in DAYS
    )
    facts = [Fact(**meta, **row, raw_hash=digest) for row in rows]
    return Report(
        config_version=config["config_version"],
        as_of=asof,
        run_id=run_id,
        run_manifest=manifest,
        samples=tuple(Sample(fact=f, horizons=horizons) for f in facts),
        blocked_reasons=(
            "DEMO",
            "NOT_IMPLEMENTED",
            *(
                f.instrument_id + ":" + f.missing_reason
                for f in facts
                if f.missing_reason
            ),
        ),
    )


def save(report: Report, directory: Path):
    directory.mkdir(exist_ok=True, parents=True)
    path = directory / f"{report.as_of:%Y%m%dT%H%M%SZ}_{report.run_id}.json"
    payload = report.model_dump_json(indent=2).encode()
    try:
        with path.open("xb") as fp:
            fp.write(payload)
    except FileExistsError:
        if path.read_bytes() != payload:
            raise ValueError("snapshot conflict") from None
    return path
