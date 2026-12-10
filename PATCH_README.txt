Macro Research V15.1c — FED 貨幣政策與金融資料（免 API Key）
適用：原 V15 / V15.1a / V15.1b；此為累積修正，包含 15.1a、15.1b 的程式。
解壓後只將 publish_web.py、official_us.py、test_web.py 上傳至既有 GitHub Repository 根目錄覆蓋。本文不需上傳。
維持原有 index.html、GitHub Pages、workflow、Secrets、公開授權設定及網站網址，不需要新增 API Key。

新增七個既有序列的直接來源：
H.15: DFF=RIFSPFF_N.D（每日百分比），DGS2=RIFLGFCY02_N.B、DGS10=RIFLGFCY10_N.B（營業日百分比）；T10Y2Y=同日 DGS10-DGS2（百分點，不補空缺）。
H.10: DEXTAUS=RXI_N.B.TA（TWD/USD），DTWEXBGS=JRXWTFB_N.B（廣義名目貿易加權美元指數，非 DXY）。
H.4.1: WALCL=RESPPMA_N.WW（週三總資產，百萬美元，不換算）。
來源：Federal Reserve Board，直接使用 release landing page 的 XML ZIP；不用即將退役的 DDP 下載網址。
https://www.federalreserve.gov/releases/h15/
https://www.federalreserve.gov/releases/h10/
https://www.federalreserve.gov/releases/h41/
https://www.federalreserve.gov/data/ddp-retirement-frequently-asked-questions.htm
https://www.federalreserve.gov/disclaimer.htm
使用明確序列代號、觀測狀態 A、單位倍率檢查、日期/量級檢查；流式 XML 解析、下載大小/時間上限、拒絕 DTD、每組獨立重試/快取。每組完整才替換該組快取。資料為最新修訂歷史而非 ALFRED 即時歷史版本。
新增 health.json: patch=15.1c，來源與 URL、fed_xml_missing、fed_fallback_cache；維持原有 observation_period/series_periods。
測試：25 項 Python 單元測試、8 組 JavaScript 引擎測試通過（合成資料）。實際 FED ZIP 在建置環境無法 DNS 解析，未完成線上檔案下載、schema 或數值比對驗收。若官方格式不同，會報錯而非假造資料。
全部七項成功且其他來源維持前次成功時：雲端 38/53；美國總經主目錄最多 30/43（四項在主目錄、另三項屬金融市場）。剩餘 15 個雲端序列待補；有效性及歷史驗證另計。
上傳 Commit 後確認 Actions build/deploy 成功。無痕視窗開啟 /data/health.json?v=151c，確認 patch=15.1c，並查看七項 state、source、observation_period 及 reason_counts。
