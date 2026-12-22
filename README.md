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
