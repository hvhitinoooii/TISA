# M00 驗收報告

Windows x64，Python 3.12.10，TSIA 0.0.1，pytest 8.4.2，Ruff 0.13.2，Pydantic 2.11.9，DuckDB 1.4.1。依 [README](../README.md) 所列命令以全新 .venv-check 安裝並執行。

|檢查|實際結果|
|---|---|
|requirements.lock、editable 安裝、pip check|PASS，No broken requirements found.|
|python -m pytest -q|PASS，40 passed in 2.89s|
|python -m ruff check .|PASS，All checks passed!|
|python -m ruff format --check .|PASS，16 files already formatted|
|python -m tsia.cli doctor|PASS，Parquet storage/runs=OK，weights=6x100，registry=12 UNVERIFIED|
|python -m tsia.cli demo 連跑兩次|PASS，DEMO EOD 2026-01-05T18:00:00+08:00 INDEX + 5 NOT_EVALUABLE|
|ingest、analyze、market、scan、backtest、report、order|PASS，子程序皆回 NOT_IMPLEMENTED，exit 2|

## 證據與覆蓋

- T001、T002、T020、T021 在 M00 範圍 PASS。test_offline 清空環境變數，阻擋 Python socket 連線與 DNS，驗證快照位元組與修改時間不變、衝突時保留原檔。未做作業系統斷網測試。
- T022 PASS。另查 src 匯入與命令分派，無券商或下單路徑。git check-ignore 確認 .env、.env.local、storage/raw、runs/demo.json、watchlists/private 與虛擬環境均忽略。
- T003、T004、T006、T007、T013、T015、T024 僅驗證 M00 子項，含重複、錯市場、未來資料、UTC 邊界、單位、缺值、六組權重、禁止盤中及機率。完整後續案例 NOT_RUN，見 ROADMAP。
- 獨立以 PowerShell ConvertFrom-Json 讀取 runs/20260105T100000Z_ab9cdbde054aed657808ef95.json，六筆各四期限，DEMO:E 缺值原因 DEMO_NO_CLOSE。Get-FileHash 核對來源與 manifest 相符。報告 SHA-256 為 8F5AA3F9ABEC7D65ABFC1E33414A6DA22A20826CEB8A743CB0F8364310E4C0D5。

## 失敗與重測

首輪沙箱 37 passed、2 errors，原因為 pytest 無法建立暫存目錄。核准環境可正常執行。新增 BUG-M00-001 回歸後修正前為 1 failed、39 passed，修正後 40 passed。以下反向比較僅在獨立程序替換方法，預期失敗且實際為 test_boundary 失敗、1 failed、1 passed。

```powershell
& $p -c "from tsia.domain.models import Fact; import pytest; Fact.visible=lambda self,t:self.available_at>=t;raise SystemExit(pytest.main(['tests/regression','-q','--tb=line']))"
```

本機 Git 初始變更可用 `git show --stat HEAD` 重查，含原始四檔、設定、套件、測試與文件。
