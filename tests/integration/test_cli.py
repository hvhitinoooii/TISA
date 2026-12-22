import socket
import subprocess
import sys

import pytest

from tsia import cli
from tsia.domain.models import Report
from tsia.reporting.demo import FIXTURE, build, save


def test_offline(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    monkeypatch.setattr(socket.socket, "connect", lambda *_: pytest.fail("network"))
    monkeypatch.setattr(socket, "getaddrinfo", lambda *_: pytest.fail("DNS"))
    monkeypatch.setattr("os.environ", {})
    assert cli.main(["doctor"]) == 0
    assert "orders=OFF" in capsys.readouterr().out
    assert cli.main(["demo"]) == 0
    (path,) = (tmp_path / "runs").glob("*.json")
    data = path.read_bytes()
    before = path.stat().st_mtime_ns
    assert cli.main(["demo"]) == 0
    assert path.read_bytes() == data and path.stat().st_mtime_ns == before
    report = Report.model_validate_json(data)
    assert report == build(FIXTURE.read_bytes())
    assert report.data_mode == "DEMO" and report.risk_review == "FAIL"
    assert report.davis.prob_double_play is report.davis.prob_double_kill is None
    assert len(report.samples) == 6
    for s in report.samples:
        assert [h.forecast_trading_days for h in s.horizons] == [1, 10, 63, 252]
        assert all(h.score is None and h.stance == "NOT_EVALUABLE" for h in s.horizons)
    assert report.samples[-1].fact.value is None
    assert report.samples[-1].fact.missing_reason == "DEMO_NO_CLOSE"
    path.write_bytes(b"original")
    with pytest.raises(ValueError, match="conflict"):
        save(report, path.parent)
    assert path.read_bytes() == b"original"


def test_storage_failure(monkeypatch, tmp_path, caplog):
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    (tmp_path / "storage").touch()
    assert cli.main(["doctor"]) == 1
    assert "FAIL storage" in caplog.text


@pytest.mark.parametrize(
    "cmd", "ingest analyze market scan backtest report order".split()
)
def test_stub(cmd):
    p = subprocess.run(
        [sys.executable, "-m", "tsia.cli", cmd, "--symbol", "DEMO:A"],
        capture_output=True,
        text=True,
    )
    assert p.returncode == 2 and p.stdout.strip() == "NOT_IMPLEMENTED"
