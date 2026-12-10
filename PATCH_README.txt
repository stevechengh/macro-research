Macro Research V15.1h — Source diagnostics and final repair
基礎版本：已部署 V15.1g。本包為差異 Patch，保留原有免 API Key 架構。

安裝：將本包內 8 個程式檔直接覆蓋至 GitHub Repository 根目錄；PATCH_README.txt 不須上傳。
Commit: V15.1h - Source diagnostics and final repair
部署後：https://stevechengh.github.io/macro-research/data/health.json?v=151h_01

修正與限制：
- DOL：年份選單辨識、候選表單與輸出結構診斷。仍需線上驗證。
- 台灣製造業生產力及工時：辨識雙語年/月表頭，不將年度平均當月資料；合併歷期月報，生產力只合併同基期。至少12個有效月份，未達24個月警告。仍需線上驗證。
- 台灣人口：支援重複表頭與全國年齡組辨識，官方CSV優先、分段查詢備援。至少12個有效月份，未達24個月警告。不填補缺值。仍需線上驗證。
- 美國總人口 POPTHM：BEA B230RC 月資料，千人；仍需線上驗證。
- health.json 新增 source_diagnostics、us_series_audit、research_coverage、source_policy_notes；日期交集僅代表資料覆蓋，不代表即時歷史回測或數值正式驗收。
- NFCI、USREC、LFWA64TTUSM647S 暫不啟用。前兩項再發布限制待確認；工作年齡人口尚未確認精確月頻季調序列。既有授權限制維持。
- PWA 資料請求避開 HTTP 快取，仍保留離線備援。

驗證目標（全部新增與修復成功、舊來源正常時）：live 49 / 56；configured 49；disabled 7；failed_configured 0；台灣27/27指標。
實際執行：52項Python單元測試、8組JS測試、模擬靜態網頁測試全部通過。本地DNS限制，未能執行官方真實檔案下載；真實HTTPS Service Worker行為也須部署驗證。不是正式數值驗收。
