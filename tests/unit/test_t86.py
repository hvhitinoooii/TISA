from hashlib import sha256

import pytest

from tsia.data.sources import URLS
from tsia.data.t86 import COLUMNS, PAGE, validate


def demo(line="DEMO1,3,1,-2,4,5,-1,6"):
    raw = ("114年01月02日 DEMO\n證券代號," + ",".join(COLUMNS) + "\n" + line).encode()
    return raw, dict(
        source_url=PAGE,
        unit="股",
        license_reviewed=True,
        sha256=sha256(raw).hexdigest(),
        trade_date="1140102",
    )


def test_local_only():
    assert validate(*demo())[1] == 1
    assert "twflow" not in URLS and PAGE not in URLS


@pytest.mark.parametrize(
    "line",
    [
        "DEMO1,3,1,-2,3,5,-1,5",
        "DEMO1,3,1,-2,4,5,-1,5",
        "DEMO1,3,,-2,4,5,-1,5",
        "DEMO1,3,1,-2,4,5,-1,6\nDEMO1,3,1,-2,4,5,-1,6",
    ],
)
def test_inconsistent(line):
    with pytest.raises(ValueError):
        validate(*demo(line))


@pytest.mark.parametrize(
    "patch",
    [
        dict(license_reviewed=False),
        dict(sha256="wrong"),
        dict(unit="張"),
        dict(trade_date="1140103"),
    ],
)
def test_provenance(patch):
    raw, meta = demo()
    with pytest.raises(ValueError):
        validate(raw, meta | patch)
