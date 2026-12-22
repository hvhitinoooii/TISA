# M01 富邦行情介接評估

狀態為等待券商審核。僅下載富邦公開文件與 AI 工具包，沒有使用券商帳戶、SDK 或網路行情服務。沒有新增正式來源、修改資料庫或完成 M01 Gate。

## 下載與靜態檢查

- [官方說明](https://www.fbs.com.tw/TradeAPI/docs/welcome/build-with-llm/)及[官方 ZIP](https://www.fbs.com.tw/TradeAPI_SDK/sample_code/fubon-neo-plugin.zip)。原檔保存在 storage/fubon-kit/fubon-neo-plugin.zip，不納入 Git。
- 243,376 位元組。SHA-256 為 `70D61D57EB9B91753F90C17F3D9E43937989DC5F8C1515AF2AE991D00F2E2272`。這是本機識別值，並未取得廠商簽章或公開校驗碼作獨立比對。
- 壓縮檔共 39 項，含目錄 6 個、Markdown 23 份、JSON 3 份、Python 7 份。CRC、名稱、相對路徑、連結及加密旗標檢查無異常。讀取外掛描述與文件，使用 AST 靜態檢視呼叫，沒有執行任何附帶程式。所有腳本都含登入相關呼叫，order_console.py 包含送單及取消操作。靜態檢查不能保證執行安全。
- 工具包提供 .codex-plugin/plugin.json，版本 1.0.0，知識基準 SDK 2.5.0。原版包含交易及帳務指引，故僅參考行情部分，另外撰寫 [.agents/skills/tsia-fubon-research/SKILL.md](../.agents/skills/tsia-fubon-research/SKILL.md)。沒有啟用原外掛，也沒有安裝其腳本、SDK、MCP 或全域設定。Skill 為文字指引，並非系統層級權限隔離。

## 後續資料設計（尚未實作）

依[歷史 K 線文件](https://www.fbs.com.tw/TradeAPI/docs/market-data/http-api/historical/candles/)，上市櫃個股日線最早可至 2010 年，指數至 2015 年；[法人文件](https://www.fbs.com.tw/TradeAPI/docs/market-data/http-api/ownership/institutional-trades/)列上市櫃自 2013 年起。每次日期區間均須小於一年。實際帳戶可用性、歷史區間、成本、流量與本機保存權限均待核。詳見 [欄位核對表](../.agents/skills/tsia-fubon-research/references/market-data.md)。

1. 使用者確認富邦審核通過且授權實測後，再確認可否只授予行情讀取權。登入與憑證由使用者自己處理，不得把登入資訊交給模型。未驗證隔離能力前，不把有交易權的 SDK 接入 TSIA。
2. 建議另設唯讀行情提供者，白名單僅含日 K、三大法人，起初保持停用。以小量授權樣本記錄請求參數、來源、時間、版本與回應雜湊，去除認證資訊。先在隔離區對帳，通過才評估接入既有 store、history 及 audit。
3. 可優先對帳 2330、2317、2454 與 6488、8069、5347，各選至少三個兩市都有官方證據的交易日。核對原價 OHLCV、買賣股數及分項，保留外資自營商和自營避險的口徑差異。單靠富邦合計不能證實所有細項，不能代替完整官方對帳。
4. 期末與資料公開時刻分開。若無可信公開時刻，以首次取得作可得時間上界。正式入庫前應重測未來時間、修訂、跨年切段、缺列、調整價與單位誤用。不可將券商日線直接當作完整歷史成分股、下市櫃事件或財報公告證據。

## 離線驗證方式

在專案下一回合以 `$tsia-fubon-research 請離線比對富邦與 FinMind 的法人欄位，不連線。` 測試選用。檔案結構驗證不等於已實際觸發技能。未執行券商登入、測試環境、行情或下單測試。
