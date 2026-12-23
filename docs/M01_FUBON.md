# M01 富邦行情介接評估

使用者已確認券商審核通過並授權單次行情測試。SDK 獨立安裝，尚未接入 TSIA 資料庫。M01 Gate 仍未通過。

## 本機憑證模式（常駐連線停用）

使用者提供的 Windows wheel 已安裝於獨立的 `.venv-fubon`。本機 SHA-256 為 `A7E55ADAC3ADB0C8FC3D5FC94360D9E0D5FC0391F437C8EADDE706374CB91C9F`，未經廠商簽章或官方雜湊獨立驗證。

`configs/fubon.local.json` 由 `configs/fubon.example.json` 複製，僅定義輸入方式，請勿填入任何個資或密碼。憑證留在專案外。設定不會限制券商端權限。

另行授權的單次測試由使用者執行 `.\.venv-fubon\Scripts\python.exe -I scripts\fubon_probe.py`。此獨立工具確認常駐設定仍停用後，僅於互動輸入 YES 後允許本次登入。使用者在本機選取憑證，於遮罩表單自行登入。查詢下列六檔在 2026-12-21 至 12-23 的未調整日 K 與法人資料。每組須有三個不同日期，檢查價格範圍、正成交量或法人淨額加總。僅寫入 `runs/fubon-review.local.txt` 狀態，LOGOUT CALLED 僅代表已呼叫登出。失敗時不自動重試。連線成功仍需另做官方逐欄對帳與授權確認。

在專案根目錄執行 `.\.venv-fubon\Scripts\python.exe -I scripts\check_fubon_offline.py` 可核對設定與套件版本。此工具不載入 SDK，不收集輸入，也沒有連線分支。

## 下載與靜態檢查

- [官方說明](https://www.fbs.com.tw/TradeAPI/docs/welcome/build-with-llm/)及[官方 ZIP](https://www.fbs.com.tw/TradeAPI_SDK/sample_code/fubon-neo-plugin.zip)。原檔保存在 storage/fubon-kit/fubon-neo-plugin.zip，不納入 Git。
- 243,376 位元組。SHA-256 為 `70D61D57EB9B91753F90C17F3D9E43937989DC5F8C1515AF2AE991D00F2E2272`。這是本機識別值，並未取得廠商簽章或公開校驗碼作獨立比對。
- 壓縮檔共 39 項，含目錄 6 個、Markdown 23 份、JSON 3 份、Python 7 份。CRC、名稱、相對路徑、連結及加密旗標檢查無異常。讀取外掛描述與文件，使用 AST 靜態檢視呼叫，沒有執行任何附帶程式。所有腳本都含登入相關呼叫，order_console.py 包含送單及取消操作。靜態檢查不能保證執行安全。
- 工具包提供 .codex-plugin/plugin.json，版本 1.0.0，知識基準 SDK 2.5.0。原版包含交易及帳務指引，故僅參考行情部分，另外撰寫 [.agents/skills/tsia-fubon-research/SKILL.md](../.agents/skills/tsia-fubon-research/SKILL.md)。沒有啟用原外掛，也沒有安裝其腳本、SDK、MCP 或全域設定。Skill 為文字指引，並非系統層級權限隔離。

## 來源範圍與正式入庫前提

依[歷史 K 線文件](https://www.fbs.com.tw/TradeAPI/docs/market-data/http-api/historical/candles/)，上市櫃個股日線最早可至 2010 年，指數至 2015 年；[法人文件](https://www.fbs.com.tw/TradeAPI/docs/market-data/http-api/ownership/institutional-trades/)列上市櫃自 2013 年起。每次日期區間均須小於一年。實際帳戶可用性、歷史區間、成本、流量與本機保存權限均待核。詳見 [欄位核對表](../.agents/skills/tsia-fubon-research/references/market-data.md)。

1. 使用者已確認審核通過，仍需確認可否只授予行情讀取權。登入與憑證由使用者自己處理，不得把登入資訊交給模型。未驗證隔離能力前，不把有交易權的 SDK 接入 TSIA。
2. 建議另設唯讀行情提供者，白名單僅含日 K、三大法人，起初保持停用。以小量授權樣本記錄請求參數、來源、時間、版本與回應雜湊，去除認證資訊。先在隔離區對帳，通過才評估接入既有 store、history 及 audit。
3. 本次抽樣 2330、2317、2454 與 6488、8069、5347，各選至少三個兩市都有官方證據的交易日。核對原價 OHLCV、買賣股數及分項，保留外資自營商和自營避險的口徑差異。單靠富邦合計不能證實所有細項，不能代替完整官方對帳。
4. 期末與資料公開時刻分開。若無可信公開時刻，以首次取得作可得時間上界。正式入庫前應重測未來時間、修訂、跨年切段、缺列、調整價與單位誤用。不可將券商日線直接當作完整歷史成分股、下市櫃事件或財報公告證據。

## 離線驗證方式

在專案下一回合以 `$tsia-fubon-research 請離線比對富邦與 FinMind 的法人欄位，不連線。` 測試選用。檔案結構驗證不等於已實際觸發技能。實際行情查詢結果見下節。

## 2026-12-23 單次六檔實測

[富邦行情使用說明](https://www.fbs.com.tw/TradeAPI/docs/market-data/intro/)要求遵循交易所及來源規範，限制轉授權、轉傳第三人等使用。API 審核與查詢成功僅證明本次可存取。未取得明示允許批次歷史下載、長期本機保存及版本留存的適用條文。尚待確認是否收費、是否有保存期限、終止後清除義務以及個人非商業研究範圍。禁止資料對外傳送。上述年度為文件所列上限，尚未驗證最早可取日。

|市場與代號|日 K 相符|法人相符|缺件|
|---|---|---|---|
|上市 2330、2317、2454|9/9|0/9|21、22、23 日個股法人|
|上櫃 6488、8069、5347|6/9|6/9|21 日兩類|

每組按代碼、交易日期、資料類別唯一識別。日 K 比原始開高低收及成交股數，禁止張股換算猜測。法人比外陸資（排除外資自營商）、投信及合併自營各買、賣、淨額與三項淨額合計。櫃買 TotalDifference 扣除 ForeignDealers-Difference 後才與富邦 total 比較。自營賣出採 Dealers-TotalSell，另一個 Dealers -TotalSell 在本次六列均無法勾稽。未驗證自營自行與避險拆分。21 組共 135 個數值欄位吻合，無已比對差異。仍缺 15 組及完整人工覆核。

官方版本固定於 [雜湊清單](../configs/fubon_review_hashes.json)。[上市 OpenAPI](https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL) 為 21、22 日，[上市開放 CSV](https://www.twse.com.tw/exchangeReport/STOCK_DAY_ALL?response=open_data) 為 22、23 日，重疊日比對一致且不重計。[櫃買行情](https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes)與[法人](https://www.tpex.org.tw/openapi/v1/tpex_3insti_daily_trading)均為 22、23 日。依資料內日期判定，下載日不能代替交易日。[上市法人開放資料回覆](https://data.gov.tw/suggests/137032)與[上櫃歷史成交資料回覆](https://data.gov.tw/suggests/136936)說明限制。未擷取限制自動下載的報表，未購買資料，未用 FinMind 當官方依據。

本機以 `.\.venv-fubon\Scripts\python.exe -I scripts\fubon_review.py` 核驗官方版本、重複及涵蓋範圍。缺檔或雜湊變更時停止。固定路徑需原本機樣本。富邦數值只在記憶體處理，無法從 Git 或狀態檔重建回應。最新一次對帳須另經使用者互動登入。測試不宣稱已驗證 PIT 或來源修訂。
