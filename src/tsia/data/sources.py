"""M01 本機研究白名單，禁止傳入任意 URL。"""

URLS = {
    "twprice": "https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL",
    "twindex": "https://openapi.twse.com.tw/v1/indicesReport/MI_5MINS_HIST",
    "twmaster": "https://openapi.twse.com.tw/v1/opendata/t187ap03_L",
    "twmargin": "https://www.twse.com.tw/exchangeReport/MI_MARGN?response=open_data&selectType=ALL",
    "twpe": "https://openapi.twse.com.tw/v1/exchangeReport/BWIBBU_ALL",
    "twrevenue": "https://openapi.twse.com.tw/v1/opendata/t187ap05_L",
    "twquarter": "https://openapi.twse.com.tw/v1/opendata/t187ap06_L_ci",
    "twevent": "https://openapi.twse.com.tw/v1/opendata/t187ap04_L",
    "otprice": "https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes",
    "otindex": "https://www.tpex.org.tw/openapi/v1/tpex_index",
    "otmaster": "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap03_O",
    "otmargin": "https://www.tpex.org.tw/openapi/v1/tpex_mainboard_margin_balance",
    "otpe": "https://www.tpex.org.tw/openapi/v1/tpex_mainboard_peratio_analysis",
    "otrevenue": "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap05_O",
    "otquarter": "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap06_O_ci",
    "otevent": "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap04_O",
    "otflow": "https://www.tpex.org.tw/openapi/v1/tpex_3insti_daily_trading",
    "tdcc": "https://opendata.tdcc.com.tw/getOD.ashx?id=1-5",
    "calendar": "https://www.twse.com.tw/holidaySchedule/holidaySchedule?response=open_data",
}
IDS = {
    key: (
        "S06"
        if key == "tdcc"
        else "S04"
        if key.endswith(("quarter", "event", "revenue"))
        else "S03"
        if key.startswith("ot")
        else "S01"
    )
    for key in URLS
}
