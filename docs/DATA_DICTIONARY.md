# M00 資料字典

- configs/data_sources.json 登錄計畫第 03 節 S01 至 S12。status 為 UNVERIFIED，license 為 UNCHECKED，enabled 為 false。fixture 獨立於真實來源。
- DEMO 共用欄位與 records 合併後形成 Fact。source_id、source_url、source_record_id、revision_id、raw_hash 分別標識來源、離線位置、紀錄、版本與原始檔 SHA-256。instrument_id 為 DEMO:INDEX 或 DEMO:A 至 E。
- asof_period_end 為台北資料日期。published_at 未知為 null，以 first_seen_at 為可得時間下限。available_at 不得晚於 first_seen_at，後者不得晚於 ingested_at。僅允許 available_at ≤ as_of。輸入需帶時區，內部使用 UTC。
- value 是合成收盤欄位。指數用 point，currency 不適用為 null。股票用 TWD/share，currency 為 TWD。有效值為正且有限。缺值須同時為 null、MISSING 且有 missing_reason。
- Report 包含 schema_version、config_version、model_version、run_id、run_manifest、as_of、samples、davis、risk_review、blocked_reasons 與聲明。每筆 horizons 依序為極短、短、中、長，固定交易日 1、10、63、252。score、coverage 和雙擊雙殺機率均為 null，原因為 NOT_IMPLEMENTED。

## M01 DuckDB

- ingestion_log 記錄 feed、source_id、source_url、raw_hash、first_seen_at、ingested_at、status、accepted、rejected。quality_issues 以來源、雜湊及列號追蹤整批隔離原因。
- facts 的 source_record_id 由來源、帶市場的字串代號、期末及級距或發言時間構成。revision_id 是正規化欄位及單位的內容雜湊。available_at 與 first_seen_at 相等。published_at 空值代表無已證實精確公告時間。
- value 是 JSON，數值以十進位字串保留精度。缺值為 null，missing_reason 列欄名。股價為元／股，原始成交量為股，指數為點，融資券為交易單位，集保為股、人與百分數。財報保留申報口徑，不拆算單季 EPS。
- 只用具時區的 asof 呼叫 tsia.data.store.query。SQL 範例為 `SELECT * FROM pit(TIMESTAMPTZ '2026-01-05 00:00:00+00') WHERE feed='twquarter'`。查無資料即無可用版本。
