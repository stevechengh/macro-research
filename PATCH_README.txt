Macro Research V15.1i — Data Quality / Final Source Repair
基礎版本：已部署的 V15.1h。只覆蓋以下 6 個根目錄檔案：
  official_us.py
  official_tw.py
  source_diagnostics.py
  publish_web.py
  sw.js
  test_web.py
本說明不用上傳。不要移除既有檔案，不需 API Key，不需變更 GitHub Actions。
Commit: V15.1i - Repair final sources and classify data quality
部署後直接開啟 https://stevechengh.github.io/macro-research/data/health.json?v=151i_01
確認 patch=15.1i、collection_summary、data_quality、source_diagnostics。

變更：
1. DOL: 實際表單 strtdate/enddate/states[] 動態選單以 YYYY 查詢，仍須唯一全國及 HTML 選項，驗證週日期、季調初領及最新觀測。未使用 FRED 作備援；官方回傳格式尚待線上驗證。
2. 台灣人口：戶政司全國每月戶口統計中英文新聞稿優先，逐月確認日期、總人口及三段年齡加總。月報清單自動發現新網址，另有已核對的歷史新聞稿網址種子（不是硬編碼數值），獨立快取、有限下載預算。原內政部 CSV 及歷史查詢備援，年度資料絕不當成月資料。至少12個月才發布，短於24個月警告；長期結構研究目標60個月，不足仍標記。
3. Census ISRATIO: 長期工作簿優先，最新與歷史發布工作簿只補缺少的日期。季調 Total business 比率以銷售、庫存交叉核對；不同發布版次註記 mixed vintages，不能視為同一修訂版或即時回測資料。未驗證官方實際工作簿版面，不保證全數補齊。
4. data_quality: 逐序列分類 VALID、SOURCE_MISSING、FETCH_FAILED、PARSE_FAILED、STALE、NOT_APPROVED、INSUFFICIENT_HISTORY 等；可同時有多個 flags。BLS 2025-10 CPI/CPS 已知缺漏以及衍生 RRSFS 保持空缺，不插值。這是資料覆蓋與擷取檢查，非數值或經濟模型驗收。
5. 生產力嘗試較早同基期月報，2016/2021 基期不同不直接拼接，未進行重定基或銜接。PWA 快取版本更新。

官方參考：
https://www.ris.gov.tw/info-liferay/app/channel/newsEnglish/1?view=top
https://www.census.gov/mtis/current/index.html
https://www.census.gov/mtis/historic_releases.html
https://www.bls.gov/cpi/additional-resources/2025-federal-government-shutdown-impact-cpi-faq.htm
https://www.bls.gov/cps/methods/2025-federal-government-shutdown-impact-cps.htm

本地驗證：59 Python tests PASS、8 JavaScript test scripts PASS、Chromium 雙國/手機/離線合成測試 PASS。
本地無法完成官方網站真實檔案下載驗證；需以線上 health.json 為準。HTTPS Service Worker 正式導覽需部署驗證。
V15.1h 實際 live=47, failed=9, configured=49, disabled=7, failed_configured=2。
V15.1i 目標（非實際結果）：live=49, failed=7, configured=49, disabled=7, failed_configured=0，台灣27/27。
