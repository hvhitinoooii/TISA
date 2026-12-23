# M00 實作說明

|任務|變更與驗收方式|
|---|---|
|M00.1|保留原始四檔，初始化本機 Git。pyproject.toml 使用 src 佈局，requirements.lock 固定 Windows Python 3.12 依賴。README 提供乾淨安裝步驟。|
|M00.2|config.py 核對初始設定、四週期及兩軸權重與來源停用狀態。domain/models.py 定義 Pydantic 契約，data/providers 保留介面。cli.py 僅記錄階段、結果或例外類別。|
|M00.3|doctor 驗證設定、fixture、時區和 DuckDB/Parquet 讀寫。demo 經 reporting/demo.py 建立六筆樣本，每筆四期限。|
|M00.4|以 unit、integration、regression 及獨立檔案核對驗證時間、缺值、報告、停用功能與不覆寫。詳見 TEST_REPORT.md。|

資料流從 tests/fixtures/demo.json 進入 build，依原始位元組產生 SHA-256，逐筆建立 Fact，再由 Report 驗證全體標的及可得時間。save 使用 UTC 截止時間和 manifest 雜湊前 24 碼命名。重跑遇同名同內容會沿用，內容不同則報錯。報告的 FAIL 表示禁止發布訊號，CLI 成功僅表示離線流程運作正常。

## BUG-M00-001 期末晚於可得日

複查時將期末改成 2027-01-05，首次看見仍為 2026-01-05。原本 build → Fact.check 僅排序時間戳，Report 再比較 available_at 與分析時間，兩處都未攔截未來期末。原測試 test_future_period 出現 DID NOT RAISE。現於 Fact.check 使用公布時間或首次看見時間的台北日期作上限，保留同日資料。回歸及整套測試已通過。來源實際公告時刻與休市日尚無外部驗證。

## M01 資料基礎

[完整 M01 實作與複查紀錄](M01_IMPLEMENTATION_NOTE.md)及[資料來源、授權與可得時間](M01_SOURCES.md)。CLI 新增 ingest、audit、backfill，使用 DuckDB PIT 資料庫。M00 的 doctor、demo 仍獨立於真實資料。M01 Gate 未完全通過。

## M01 第二輪

已實作 22 組補充介接、下市及日曆衝突檢查、分業財報交叉核對與上市法人離線格式驗證。完整行為、失敗重現及修正在 [第二輪說明](M01_IMPLEMENTATION_NOTE.md)。[來源及使用範圍](M01_SOURCES.md)與[對帳證據索引](M01_EVIDENCE.json)另列。現階段仍有資料及授權缺口，M01 未通過。

## M01 第三輪

詳見 [FinMind S13 實作與對帳](M01_FINMIND.md)。新增有限範圍的個人研究資料、獨立核對與實庫重建稽核。保留官方資料優先與時間限制。Gate 尚未通過。

## M01 富邦離線準備

新增專案限定的 tsia-fubon-research 文字技能。工具包 1.0.0 未直接啟用，未安裝券商 SDK 或變更正式來源。見 [靜態檢查與介接設計](M01_FUBON.md)。

## M01 富邦六檔對帳（2026-12-23）

使用者已確認 API 審核通過。獨立 SDK 2.5.0 環境，新增本機遮罩登入、官方樣本雜湊及記憶體對帳。原終端隱藏輸入無回饋，改用檔案選擇器及圓點表單。僅有日 K 與法人兩個行情查詢。使用者手動登入完成六檔三日實測。36 組中 21 組逐欄相符，15 組缺官方依據，不能以富邦回應內部一致性替代。詳見[比對欄位及來源](M01_FUBON.md)。

M01 Gate FAIL。未取得批次保存適用授權，未開通正式供應者、增量或 PIT 寫入，既有庫及 Gate 不變。完整測試 116 passed。止於 M01。
