# 富邦研究用離線核對表

整理依據為富邦官方 AI 工具包 fubon-neo 1.0.0 的 api-quick-reference、language-version-matrix、error-troubleshooting，以及下列公開文件。工具包知識基準為 SDK 2.5.0，實際 SDK 版本、服務權限及授權尚未驗證。

## [歷史 K 線](https://www.fbs.com.tw/TradeAPI/docs/market-data/http-api/historical/candles/)

只評估上市櫃普通股 D 日線及指數。核對市場、代碼字串、日期、調整基準、幣別。from 到 to 必須小於一年，切段時驗首末日、重複與漏日。不要把文件最早年份當作個股實際起點。

- 原始日線明確使用 adjusted=false。還原序列需獨立存放並確認公司行動及歷史版本，避免用後來的調整回填過去。
- data.date 為交易日期，open、high、low、close 為 OHLC。普通股日線 volume 為股，turnover 為元，兩者分開。指數需另查單位。不可套用分 K 張數轉換。
- 價格須為正且在高低範圍內。缺值、零量、停牌及休市分開處理。不得將缺失、未授權或空回應當成零。

## [三大法人](https://www.fbs.com.tw/TradeAPI/docs/market-data/http-api/ownership/institutional-trades/)

工具包列 Python ownership.institutional_trades 需 SDK 2.4.0 以上。未呼叫。日期區間小於一年。以股為單位，逐日逐檔對齊。

|富邦欄位|FinMind 同口徑核對|
|---|---|
|foreign.net|Foreign_Investor，排除 Foreign_Dealer_Self|
|trust.net|Investment_Trust|
|dealer.net|Dealer_self 加 Dealer_Hedging，任一缺值則無法核對|
|total|上述三項完整時相加，不直接套用含外資自營商的總數|

每組 net 都應等於 buy 減 sell。不能從合計反推自行及避險分項。缺列保留原因，無法確認是否無交易時不補零。舊年度分類變更須另查適用日期。

## TSIA 核對順序

先查市場及生效日，再查時區、單位、狀態和來源。未核准資料不進正式 PIT。抽樣兩市各至少三檔、三個不同交易日，保留逐欄差異、證據雜湊及可得時間，另做邊界失敗測試。未達 Gate 則明示未通過。
