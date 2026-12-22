# TISA
A finance and stock AI agent

# TSIA 0.0.1｜M00 離線基線

僅供本機測試。所有標的及數值皆為 DEMO 合成資料，無真實行情、分析、機率或下單功能。

## Windows PowerShell

在專案根目錄以 64 位元 Python 3.12 執行。首次安裝需套件來源或本機快取。使用全新目錄建立環境，無需啟用腳本或 API key。

```powershell
python --version
python -m venv .venv-new
$p = '.\.venv-new\Scripts\python.exe'
& $p -m pip install -r requirements.lock
& $p -m pip install --no-index --no-build-isolation -e ".[test]"
& $p -m pip check
& $p -m pytest -q
& $p -m ruff check .
& $p -m ruff format --check .
& $p -m tsia.cli doctor
& $p -m tsia.cli demo
Get-FileHash runs/*.json
```

現有驗收環境可直接設定 `$p = '.\.venv-check\Scripts\python.exe'`，從 pip check 起執行。安裝後可離線使用。doctor 會讀取設定及樣本，並在 storage、runs 建立後移除隨機命名的 Parquet 探測檔。demo 將快照寫入 runs。成功回傳 0，診斷失敗回傳 1，未實作命令回傳 2。環境變數 TSIA_LOG_LEVEL 可設 WARNING。

參閱 [實作說明](docs/IMPLEMENTATION_NOTE.md)、[驗收](docs/TEST_REPORT.md)、[資料字典](docs/DATA_DICTIONARY.md)、[限制](docs/KNOWN_ISSUES.md) 與 [進度](docs/ROADMAP.md)。

## M01 本機資料基礎（驗收尚有缺口）

安裝沿用上方指令，請重新安裝 requirements.lock 以加入 pytz。下列指令以專案根目錄為工作目錄。ingest 需連網，all 會逐一取得 19 組公開資料，僅供本機研究。每組回傳狀態、新增版本數、錯誤列數。doctor 只診斷 M00 離線環境。

```powershell
& $p -m tsia.cli ingest --source twprice
& $p -m tsia.cli ingest --source all
& $p -m tsia.cli audit
```

audit 可離線重跑。缺少任一白名單來源、最近失敗或逾期均回傳非零。歷史檔匯入使用 `backfill --source twprice`，來源代號可換成白名單其他項目。將授權且可追溯的原格式檔放在 storage/inbox/twprice/，每批最多 31 組，使用同名 .raw 和 .json。JSON 必須包含 source_url、sha256、license_reviewed（審查確認後為 true），上市融資另需原始 content_disposition。未曾記錄的舊檔以匯入當下為首次可得，遇到已有資料的不同版本停止。不可直接匯入私人名單或網站查詢頁。

詳見 [M01 實作](docs/M01_IMPLEMENTATION_NOTE.md)、[來源及授權](docs/M01_SOURCES.md)、[驗收結果](docs/TEST_REPORT.md)。

## M01 第二輪補強

目前白名單共 41 組。新增 22 組可用 `& $p -m tsia.cli ingest --source supplement` 手動更新。重新執行 `& $p -m tsia.cli audit` 檢查原始檔、來源日期及異常。資料稽核通過不代表來源完整，M01 Gate 仍未通過。詳見 [補強紀錄](docs/M01_IMPLEMENTATION_NOTE.md) 與 [官方樣本索引](docs/M01_EVIDENCE.json)。

`& $p scripts/verify_official.py` 使用本機 36 份固定樣本，先檢查雜湊。Git 僅保留來源網址及雜湊。其他環境缺少原始樣本時無法重播本次對帳。最新線上資料不能當作舊樣本。

若有已確認使用權的上市法人 CSV，`& $p -m tsia.cli check-t86` 僅檢查 storage/inbox/twflow/T86.csv 及同目錄 manifest.json。後者需包含 source_url（https://www.twse.com.tw/zh/trading/foreign/t86.html）、trade_date（YYYYMMDD）、unit（股）、sha256 與 license_reviewed（經查核後為 true）。不會連網、匯入或發布，不代表已取得授權。

## M01 第三輪｜FinMind 固定歷史樣本

[授權、對帳方法與限制](docs/M01_FINMIND.md)。資料來源為 FinMind、TWSE、TPEx 及公司公告。只供本機非商業研究。41 組官方來源維持獨立；S13 另有 12 批固定樣本。未完成 M01 全部驗收。

```powershell
$p = '.\.venv-check\Scripts\python.exe'
& $p -m tsia.cli finmind verify
& $p -m tsia.cli finmind import
& $p -m tsia.cli audit
& $p -m pytest -q
& $p -m ruff check .
& $p -m ruff format --check .
```

verify 與 import 需要原本的 storage/fincheck、storage/audit 和 storage/recheck。原始檔不在 Git。finmind fetch 可連網補缺的供應商樣本，若已更新或缺少固定官方參照檔則無法重現，會拒絕寫入。pytest 使用獨立測試資料。
