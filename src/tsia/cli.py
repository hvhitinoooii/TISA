import logging
import os
import sys
from uuid import uuid4
from zoneinfo import ZoneInfo

import duckdb

from tsia.config import ROOT
from tsia.reporting.demo import FIXTURE, build, save


def probe(directory):
    directory.mkdir(exist_ok=True, parents=True)
    path = directory / f"{uuid4().hex}.parquet"
    with duckdb.connect(
        ":memory:", config={"autoinstall_known_extensions": "false"}
    ) as db:
        try:
            db.sql("select 1 as probe").write_parquet(str(path))
            if db.read_parquet(str(path)).fetchall() != [(1,)]:
                raise ValueError("Parquet")
        finally:
            path.unlink(missing_ok=True)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    logging.basicConfig(
        level=logging.WARNING
        if os.getenv("TSIA_LOG_LEVEL") == "WARNING"
        else logging.INFO
    )
    if not argv or argv[0] in ("-h", "--help"):
        print(
            "tsia doctor | demo | ingest --source KEY | backfill --source KEY | audit | check-t86 | finmind verify/fetch/import (analyze market scan backtest report: NOT_IMPLEMENTED)"
        )
        return 0 if argv else 2
    if argv[0] == "finmind":
        if len(argv) != 2 or argv[1] not in ("fetch", "verify", "import"):
            print("NOT_IMPLEMENTED")
            return 2
        from tsia.data.finmind_review import run_review

        try:
            return run_review(ROOT / "storage", argv[1])
        except (OSError, ValueError, KeyError, TypeError, duckdb.Error) as exc:
            logging.error("FinMind FAIL (%s)", type(exc).__name__)
            return 1
    if argv == ["check-t86"]:
        from tsia.data.t86 import check_file

        return check_file(ROOT / "storage/inbox/twflow")
    if argv[0] in ("ingest", "audit", "backfill"):
        from tsia.data.sync import run

        return run(argv)
    if argv not in (["doctor"], ["demo"]):
        print("NOT_IMPLEMENTED")
        return 2
    stage = "config / registry / DEMO schema"
    try:
        report = build(FIXTURE.read_bytes())
        local = report.as_of.astimezone(ZoneInfo("Asia/Taipei"))
        if argv == ["doctor"]:
            for folder in ("storage", "runs"):
                stage = f"{folder} DuckDB/Parquet read/write"
                probe(ROOT / folder)
            print(
                f"PASS DEMO EOD {local.isoformat()} Python={sys.version.split()[0]} DuckDB={duckdb.__version__} Parquet storage/runs=OK"
            )
            print(
                "weights=6x100 DEMO_registry=12 UNVERIFIED DEMO_live=OFF orders=OFF probability=OFF LLM=none analysis=NOT_IMPLEMENTED"
            )
        else:
            stage = "snapshot"
            path = save(report, ROOT / "runs")
            print(f"DEMO EOD {local.isoformat()} INDEX + 5 NOT_EVALUABLE {path.name}")
        logging.info("M00 %s PASS", argv[0])
        return 0
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        duckdb.Error,
    ) as exc:
        logging.error("FAIL %s (%s)", stage, type(exc).__name__)
        return 1


if __name__ == "__main__":
    sys.exit(main())
