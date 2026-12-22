"""僅做本機 T86 結構檢查。沒有下載或發布路徑。"""

import csv
import io
import json
import re
from datetime import datetime
from hashlib import sha256
from zoneinfo import ZoneInfo

from tsia.data.normalizer import day

PAGE = "https://www.twse.com.tw/zh/trading/foreign/t86.html"
COLUMNS = (
    "外陸資買賣超股數(不含外資自營商)",
    "外資自營商買賣超股數",
    "投信買賣超股數",
    "自營商買賣超股數",
    "自營商買賣超股數(自行買賣)",
    "自營商買賣超股數(避險)",
    "三大法人買賣超股數",
)


def validate(raw, meta):
    if (
        meta["source_url"] != PAGE
        or meta["unit"] != "股"
        or meta["license_reviewed"] is not True
        or meta["sha256"] != sha256(raw).hexdigest()
    ):
        raise ValueError("provenance")
    period = day(meta["trade_date"])
    if period > datetime.now(ZoneInfo("Asia/Taipei")).date():
        raise ValueError("date")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp950")
    reader = csv.reader(io.StringIO(text), strict=True)
    positions = None
    codes = set()
    for row in reader:
        if not row:
            continue
        if positions is None:
            header = [s.strip().replace("（", "(").replace("）", ")") for s in row]
            if header[0] != "證券代號":
                match = re.search(r"(\d{3,4})年(\d{1,2})月(\d{1,2})日", "".join(row))
                if match:
                    y, m, d = match.groups()
                    if day(f"{y}{int(m):02}{int(d):02}") != period:
                        raise ValueError("title date")
                continue
            if any(header.count(c) != 1 for c in ("證券代號", *COLUMNS)):
                raise ValueError("fields")
            positions = [header.index(c) for c in COLUMNS]
            continue
        code = row[0].strip()
        if not re.fullmatch("[A-Za-z0-9]+", code) or code in codes:
            raise ValueError("identity")
        codes.add(code)
        numbers = []
        for i in positions:
            field = row[i].strip()
            if not re.fullmatch(r"[+-]?(?:\d+|\d{1,3}(?:,\d{3})+)", field):
                raise ValueError("share count")
            numbers.append(int(field.replace(",", "")))
        foreign, foreign_dealer, trust, dealer, own, hedge, total = numbers
        if dealer != own + hedge or total != foreign + foreign_dealer + trust + dealer:
            raise ValueError("total")
    if not codes:
        raise ValueError("no rows")
    return period, len(codes)


def check_file(folder):
    try:
        meta = json.loads((folder / "manifest.json").read_bytes())
        period, count = validate((folder / "T86.csv").read_bytes(), meta)
    except (OSError, KeyError, ValueError, TypeError, IndexError, csv.Error):
        print("S02 NOT_VERIFIED NO_IMPORT")
        return 1
    print("S02 FORMAT_ONLY NO_IMPORT", period, count)
    return 0
