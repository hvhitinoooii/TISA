# M01 來源與證據範圍

查核日期為 2026-12-22。只供本機研究，原始回應和資料庫均在 Git 忽略區。每一正式路徑列於 [sources.py](../src/tsia/data/sources.py)。以下為本次成功取得的範圍，沒有假定每天一定準時更新。19 組均可無金鑰取得，未支付費用。未確認服務保證或固定頻率配額，逐次間隔 1.5 秒，逾時 20 秒，最多重試一次。

|來源與項目|官方文件或資料集|本次涵蓋及限制|
|---|---|---|
|S01、S03 日行情|[上市](https://data.gov.tw/dataset/11549)、[上櫃](https://data.gov.tw/dataset/11371)|2026-12-21 與 22 各一天。全表含其他證券，禁止直接當普通股清單|
|兩市指數、主檔|[證交所 API](https://openapi.twse.com.tw/)、[櫃買 API](https://www.tpex.org.tw/openapi/)、[上市主檔](https://data.gov.tw/dataset/18419)|加權與櫃買從 12 月 1 日起各 15、16 筆。主檔各一天，無下市歷史|
|S01 交易日曆|[開休市](https://data.gov.tw/dataset/11761)|2027 年例外日 29 筆。未來排程不當作已成交；兩市已發生交易日另查指數|
|S01、S03 融資融券|[上市](https://data.gov.tw/dataset/11680)、[上櫃](https://data.gov.tw/dataset/11387)|12 月 21 日；上市 CSV 以 Content-Disposition 中的日期判定|
|兩市估值|[上市](https://data.gov.tw/dataset/11547)、[上櫃](https://data.gov.tw/dataset/11373)|12 月 21、22 日。P/E、P/B 與殖利率原值，不推導 EPS|
|S03 法人|[上櫃明細](https://data.gov.tw/dataset/11856)|12 月 22 日。外陸資不含外資自營商、投信、自營及合計，無自營避險拆分|
|S06 集保|[集保戶股權分散表](https://data.gov.tw/dataset/11452)|12 月 18 日，週資料，以代號與級距區分，未冒稱某特定受益人|
|S04 公開資訊觀測站彙整|經兩交易所 API 的公司月營收、一般業[上市季報](https://data.gov.tw/dataset/91998)、[上櫃季報](https://data.gov.tw/dataset/94853)及每日重大訊息|2026 年 11 月營收、第三季一般業綜合損益、12 月 21 日發言。未涵蓋全產業全套報表或全部公告類型|
|S02 上市法人|[證交所 T86](https://www.twse.com.tw/zh/trading/foreign/t86.html)|停用。未取得可確認的自動下載授權，未列入白名單|

## 授權與取樣順序偏差

[政府資料開放授權條款](https://data.gov.tw/license)僅適用其涵蓋的資料集。正式連接限兩交易所明列可介接的 OpenAPI、政府目錄明列的 CSV。不得推定所有網站資料都可再利用。保留出處，不提供再散布或商用授權結論。

[證交所條款](https://www.twse.com.tw/zh/page/terms/use.html)與[櫃買條款](https://www.tpex.org.tw/zh-tw/gtsm_disclaimer.html?l=zh-tw)均限制未經同意的自動下載。我先查了 OpenAPI 文件與開放資料目錄，但在讀完兩站該項限制前，已用命令列取樣網站個股月表、全市場日表、T86 與帶日期的融資及日曆頁面。這些網站路徑的使用許可未確認。已停止此方式，既有樣本僅存本機 storage/audit，未進正式 PIT、Git 或定期下載清單。歷史抽樣比對僅證明兩份表數值相符，授權與正式下載管線仍須另驗。

## 可得時間與覆蓋

所有來源 published_at 為 null，原因為無法由這批來源證實首次公開的精確時刻。發言時間、出表日期、期末或收盤均不等於公開時間。以完整下載後首次看到該版本的 UTC 時間為 available_at。回填也採當次匯入時間。資料日期不同的批次不可視為同日；新鮮度為本地預警假設，並非官方承諾。

## 第二輪查核（以本節補充前次範圍）

依兩交易所 API 文件的開放介接範圍及政府資料集提供的下載網址抽樣。限定個人本機研究，無付費、無金鑰。補強清單見 [SUPPLEMENT](../src/tsia/data/sources.py)。查核檔案的原始網址與 SHA-256 見 [M01_EVIDENCE.json](M01_EVIDENCE.json)，不包含任何報價或公司財務原值。

|來源|查核結果|
|---|---|
|[上市法人官方回覆](https://data.gov.tw/suggests/137032)|證交所說明資料未授權開放於政府平台。未找到明確允許自動化的免費 T86，維持停用。資料集 11856 僅屬上櫃，沒有替代上市|
|[終止上市公司](https://data.gov.tw/dataset/11543)|OpenAPI 與政府 CSV 共 267 筆日期、代號、名稱一致。涵蓋 2001-01-20 至 2026-12-21，不推定更早歷史或生效區間。[終止上櫃網頁](https://www.tpex.org.tw/zh-tw/mainboard/listed/delisted.html)未確認自動擷取權限，未下載|
|[上市日成交](https://data.gov.tw/dataset/11549)、[收盤及月均價](https://data.gov.tw/dataset/11548)、[上櫃收盤](https://data.gov.tw/dataset/11371)|上市 CSV 取得 12 月 22 日，OpenAPI 為 21 日。不同日期分開。上櫃 CSV 與 API 交易量口徑可能不同，只對帳同日收盤。沒有取得授權多年日檔|
|[月成交](https://openapi.twse.com.tw/)、[年成交](https://data.gov.tw/dataset/11551)|僅 2026 年 11 月、2025 年度。列數包含其他證券，不代表歷史日數|
|[每日市場成交](https://data.gov.tw/dataset/11672)、[櫃買中心 OpenAPI](https://www.tpex.org.tw/openapi/)|日成交表與指數日期及點數比對。實際交易日證據只有當月，例外日曆另見 11761|
|[上市權息](https://data.gov.tw/dataset/89748)、[上櫃權息](https://data.gov.tw/dataset/11634)|預告共 95 筆，並非已生效事件。金管會[上市](https://data.gov.tw/dataset/103534)與[上櫃](https://data.gov.tw/dataset/103536)資本變動統計只有市場彙總，未用於個股|
|[公開資訊觀測站](https://mops.twse.com.tw/)、[財務比較說明](https://mopsfin.twse.com.tw/terms)|透過兩交易所公開介面 t187ap06、07、14 讀取損益、資產負債與各產業 EPS。詳見[上市 EPS](https://data.gov.tw/dataset/20756)、[上市一般業資產負債](https://data.gov.tw/dataset/94831)、[上櫃金融業](https://data.gov.tw/dataset/91965)。未對 MOPS 查詢頁自動擷取，未得逐份實際申報公開時刻|

上市六類均有回應。上櫃一般、證券期貨有發行人，其餘四類只有空白列，未啟用。異業上櫃資產負債表首次 HTTP 525，重試取得空白列。無法依此判斷其他期別是否有公司。

## 第三輪 S13

[FinMind 來源審查](M01_FINMIND.md)。查詢 URL 與回應雜湊見 [供應商清單](../configs/finmind_review.json)，官方參照檔雜湊見 [對照清單](../configs/finmind_official.json)。Free 僅限本機非商業用途，不對外提供原始資料。TWSE 上市法人及未確認的下櫃紀錄仍未採用。
