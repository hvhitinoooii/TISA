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

## M01 驗收報告（2026-12-22）

**Gate 未通過。** 程式檢查與來源授權分開判定。執行環境為 Windows Python 3.12.10、DuckDB 1.4.1、pytz 2025.2。指令沿用 README 的 $p，驗收使用 .venv-check。

|指令或檢查|結果|
|---|---|
|pip check|PASS，No broken requirements found.|
|python -m pytest -q|PASS，61 passed in 6.89s，含原有 40 項|
|python -m ruff check .|PASS，All checks passed!|
|python -m ruff format --check .|PASS，25 files already formatted|
|python -m tsia.cli doctor 及 demo|PASS，原 DEMO 快照未改變|
|python scripts/reconcile.py|PASS，兩市各 3 檔 × 3 日期，18 組 OHLC 相符。只讀現有本機樣本，Git 不含行情，無樣本無法重跑|
|python -m tsia.cli ingest --source all|PASS，19 個來源回應、97,209 個紀錄鍵、9,705 筆含缺欄、0 批隔離|
|python -m tsia.cli ingest --source twprice|PASS，再抓回傳 twprice UNCHANGED 0 0|
|python -m tsia.cli audit|PASS，當次 exit 0；日期推移後可能因逾期失敗|
|反轉 PIT SQL 比較|PASS，替身故意改為 >=，test_revision 在可得前一微秒斷言失敗，1 failed、13 deselected|
|歷史回填|合成測試 PASS，已拒絕未審查、雜湊不符及重疊。真實多年批次 NOT_RUN，未取得授權檔案|
|完整來源與授權|FAIL，S02、歷史主檔、完整日曆和財報覆蓋不足，詳 M01_SOURCES.md|

兩套官方表的歷史對帳日期為 2025-01-02、01-03、01-06。上市 2330、2317、2454，上櫃 6488、8069、5347。另以列、欄互換方式逐一核對收盤值。這些比對不是歷史 OpenAPI 全流程驗證。上櫃月表的量採千股顯示，未把它與日表股數直接比較。

T003–005 含錯市場、矛盾 OHLC、重複、未來期末、修訂先後。T006–007 部分涵蓋時區、週末與單位。T009 含集保提前可見負測試和逾期邊界。T011–012 含前導零、名稱歧義、歷史清單不可回推，真實退市案例 NOT_RUN。M02 起及 DAV 全數 NOT_RUN。

```powershell
& $p -c "import tsia.data.store as s,pytest;s.DDL=s.DDL.replace('available_at <= cutoff','available_at >= cutoff');raise SystemExit(pytest.main(['tests/integration/test_m01.py','-k','revision','--tb=line','-q']))"
```

故障與復測過程詳見 [M01 Implementation Note](M01_IMPLEMENTATION_NOTE.md)。Git 差異可用 git diff --stat e31f8eb HEAD 核對。

## M01 第二輪複測

2026-12-22，Windows Python 3.12.10，使用 .venv-check。最終結果如下。

|命令|結果|
|---|---|
|python -m pip check|PASS，無相依性問題|
|python -m pytest -q|PASS，78 passed in 5.37s|
|python -m ruff check .、python -m ruff format --check .|PASS，30 個檔案格式一致|
|python -m tsia.cli doctor、demo、audit|PASS，audit exit 0。僅代表已啟用資料通過稽核|
|python -m tsia.cli ingest --source supplement|PASS，22 組新增共 114,263 筆，新增批次隔離 0。實庫共 211,472 筆，11,883 筆含缺值|
|python scripts/verify_official.py|PASS，36 份固定樣本 SHA-256 一致。下市 267，上市日檔 1,403 同鍵、其中 1,378 有收盤值；3 筆無對應且本身缺收盤。上櫃抽樣 3 檔。兩市指數分別 15、16 日相符|
|財報核對|PASS，上市 1,091、上櫃 903 組發行人及期間相符，核對 EPS 原值與資產負債恆等式。上櫃四類空列 NO_DATA|
|前節相同 PIT 反向測試|預期失敗，test_revision 1 failed、16 deselected。正式 PIT 未變更|
|python -m tsia.cli check-t86|沒有合法實檔，S02 NOT_VERIFIED NO_IMPORT，exit 1。真實對帳 NOT_RUN|

最初補強測試 2 failed、4 passed，加入 CSV 及期末負測試後 3 failed、5 passed。移除對兩次取時必有間隔的假設，改查實際可得時間前一微秒。修復後新增整合測試 8 passed。詳見 M01_IMPLEMENTATION_NOTE.md。另以獨立 SQL 查 2026-01-05 UTC 沒有可見版本。所有資料日期晚於可得日的列均為日曆或權息預告。

**里程碑 Gate 未通過**。以上未新增合法的兩市三日完整日線驗收，原先網站樣本的授權缺口仍在。多年日檔、完整歷史主檔與日曆、上市法人及全套財報仍待補。M02 以後 NOT_RUN。變更比較可執行 git diff --stat 3481c15 HEAD。

## M01 第三輪驗收

Windows Python 3.12.10。2026-12-22 實際重跑，指令使用 README 的 $p。

|命令|實際結果|
|---|---|
|python -m pip check|PASS，無依賴衝突|
|python -m pytest -q --tb=short|PASS，100 passed in 11.20s，其中新增 22 項|
|python -m ruff check .、python -m ruff format --check .|PASS，33 files already formatted|
|python -m tsia.cli doctor、demo、audit|PASS，audit exit 0|
|python scripts/verify_official.py|PASS，36 份本機樣本雜湊一致；沿用第二輪資料範圍|
|python -m tsia.cli finmind verify|PASS，23 份第三方、12 份官方樣本，具體對帳範圍見 [第三輪紀錄](M01_FINMIND.md)|
|python -m tsia.cli finmind import|PASS，12 批新增 14,458 筆，重跑 12 批 UNCHANGED；逐列回查 14,458 筆相符|
|finmind fetch 全新環境重播|NOT_RUN，實際取樣使用公開 API 小量請求。歷史版本可能已更新，不能以其他日期替代|

實庫共 225,930 筆、53 個 feed，含 11,885 筆缺值紀錄。S13 有 2 筆無報價。獨立 SQL 查詢 2026-12-21 23:59 UTC 無 S13 可見版本，S13 沒有非正有效收盤價，未寫入任何上市法人數值。

以下替身故意反轉 PIT 條件，test_unchanged_and_cutoff 如預期失敗（1 failed、21 deselected），正式 SQL 未修改。

```powershell
& $p -c "import tsia.data.store as s,pytest;s.DDL=s.DDL.replace('available_at <= cutoff','available_at >= cutoff');raise SystemExit(pytest.main(['tests/integration/test_finmind.py','-k','unchanged_and_cutoff','--tb=line','-q']))"
```

M01 完整 Gate 仍未通過。未完成項目見 ROADMAP。變更核對使用 git diff --stat 50a65d7 HEAD。

## M01 富邦離線準備

官方 ZIP 靜態結構及 CRC 檢查 PASS，7 份 Python 僅作 AST 檢查。內建 quick_validate.py 對專案版技能回傳 Skill is valid!；安裝前後位元組、僅兩份 Markdown 與文件連結檢查 PASS。驗證器使用隔離目錄中的 PyYAML 6.0.3。python -m pytest -q --tb=short 實測 100 passed in 11.48s。python -m ruff check . 及 python -m ruff format --check . 通過，33 個檔案格式一致。上述為離線檢查；券商服務、登入與行情測試 NOT_RUN，等待審核。下單功能不在範圍內。

## M01 富邦對帳（2026-12-23）

- PASS，獨立 SDK 執行 python -I scripts/fubon_probe.py，使用者登入、初始化成功，日 K 與法人各 18 組均符合基本結構與勾稽，已呼叫登出。無交易測試。
- FAIL，官方完整對帳。獨立彙整狀態檔 36 個唯一鍵，日 K 15 MATCH、3 NO_REFERENCE，法人 6 MATCH、12 NO_REFERENCE。沒有 MISMATCH 或 ERROR。詳見 [M01_FUBON](M01_FUBON.md)。
- PASS，python -m pytest -q --basetemp <全新專案暫存目錄> --tb=short，116 passed in 8.03s。新增 16 項 DEMO 測試包含缺列、單位、錯股、日期、買賣淨額、漏掉單組、錯欄及錯誤訊息遮蔽。ruff check . 與 ruff format --check . 通過，37 檔。
- NOT_RUN，富邦歷史增量、修訂、PIT 保存與回放。授權及完整官方對帳前提未滿足。
