"""核對交易所個股月表與每日全市場表。僅輸出比對結果。"""

import json
from decimal import Decimal
from pathlib import Path


def read(key):
    return json.loads(Path("storage/audit", key + ".json").read_bytes())


def num(value):
    return Decimal(value.replace(",", ""))


def check():
    for market, codes, cols in [
        ("tw", ["2330", "2317", "2454"], [5, 6, 7, 8]),
        ("ot", ["6488", "8069", "5347"], [4, 5, 6, 2]),
    ]:
        for i, code in enumerate(codes, 1):
            monthly = read(market[0] + str(i))
            if market == "ot":
                monthly = monthly["tables"][0]
            if code not in monthly.get("subtitle", monthly["title"]):
                raise ValueError(code)
            for d in ["02", "03", "06"]:
                daily = read(market + d)
                if daily["date"] != "202501" + d:
                    raise ValueError(d)
                (row,) = [
                    r
                    for t in daily["tables"]
                    for r in t.get("data", [])
                    if r[0] == code
                ]
                (ref,) = [r for r in monthly["data"] if r[0] == "114/01/" + d]
                if [num(row[j]) for j in cols] != list(map(num, ref[3:7])):
                    raise ValueError((market, code, d))
                print(market, code, "202501" + d, "OHLC PASS")


if __name__ == "__main__":
    check()
