import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DAYS = dict(ULTRA_SHORT=1, SHORT=10, MEDIUM=63, LONG=252)


def validate(config, registry):
    baseline = json.loads((ROOT / "initial_research_config.json").read_bytes())
    if set(config["horizons"]) != set(DAYS):
        raise ValueError("horizons")
    groups = [v["weights"] for v in config["horizons"].values()]
    groups.extend(
        config["davis"][key] for key in ("earnings_weights", "multiple_weights")
    )
    for group in groups:
        if (
            any(type(w) is not int or w < 0 for w in group.values())
            or sum(group.values()) != 100
        ):
            raise ValueError("weights")
    # Freeze the initial profile and safety switches until explicitly versioned.
    if json.dumps(config, sort_keys=True) != json.dumps(baseline, sort_keys=True):
        raise ValueError("profile mismatch")
    if (
        any(
            config[k] is not False
            for k in (
                "intraday_enabled",
                "real_order_execution_enabled",
                "probability_output_enabled",
            )
        )
        or config["llm_provider"] != "none"
        or config["default_mode"] != "EOD"
    ):
        raise ValueError("unsafe mode")
    if [s["source_id"] for s in registry] != [f"S{i:02}" for i in range(1, 13)] or any(
        s["enabled"] is not False
        or s["status"] != "UNVERIFIED"
        or s["license"] != "UNCHECKED"
        for s in registry
    ):
        raise ValueError("source registry")
    return config


def load():
    return validate(
        *(
            json.loads((ROOT / "configs" / name).read_bytes())
            for name in ("default.json", "data_sources.json")
        )
    )
