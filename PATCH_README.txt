Macro Research V15.1j — Final source repair & research data guard
適用：已部署 V15.1i 的 GitHub repo main。只覆蓋本 ZIP 內 10 個檔案（本說明不需上傳）。
不增加 API Key、不修改 Workflow、不解除未授權來源限制。

修改：
1. official_us.py：依 V15.1i 真實 DOL 雙層表頭，正規化 S.A.、N.S.A.，辨識空白日期欄；只採 Initial Claims S.A.，排除未季調、因子、四週平均及續領。最新週與缺漏率檢查。
2. official_tw.py：人口只採逐月、可追溯戶政司全國統計月報；新增 2024-12 至 2025-07 8 個已查核報告連結。逐月原始年齡人口加總檢核，改用新 cache namespace，停用來源不清楚的舊人口 fallback；不使用年度資料填入月資料。來源索引涵蓋最多36個候選月；60個月仍為目標，非完成承諾。
3. source_diagnostics.py / publish_web.py：人口 observation_sources 逐月來源，連續共同樣本、研究覆蓋門檻（月60、季20）；US ISRATIO 使用2026/2027已查核 Census 發布日（次日判逾期，範圍外採120天估計），TW_COST採120天暫定估計，不宣稱是國發會正式日程。保留 mixed vintages 與已知官方缺漏。
4. index.html / backtest_engine.js：精確月份／季端點成長率、缺少最新基期不沿用舊值；網頁資料品質展開區；歷史回測選擇至少60個月、比率顯示要求有效分類60月且兩實際類別各至少12月，仍保留原始混淆矩陣及輸出 eligibility；不是統計模型校準。
5. sw.js：更新 PWA 快取 namespace。
6. test_web.py / test_backtest.js / test_static_browser.py：回歸測試。

測試：68 Python unittest、8 JS suites、Chromium 390x844 US/TW 模擬資料靜態頁面（含品質區與成長率缺漏測試）通過。DOL 表頭來自實際 health.json，數值測試為重建 fixture，非完整真實下載驗證。正式 GitHub / HTTPS / 官方來源須部署後驗收。

部署：上傳10個檔案到 repo 根目錄，Commit: V15.1j - Final claims repair and data quality guards
待 GitHub Actions build & deploy 成功，再 Ctrl+F5，直接開：
https://stevechengh.github.io/macro-research/data/health.json?v=151j_01
確認 patch:15.1j，目標 live=49, failed=7, failed_configured=0（實際值未驗證，可含 cache）。人口歷史筆數可能降低，因為移除無法追溯的12筆，不應以筆數作唯一驗收標準。檢查 population observation_sources 與 series_periods 對應；US ICSA rows/series_audit；research_coverage 連續期間。若不符合，保留錯誤而非虛構資料。

未完成：60個月完整台灣人口／生產力／工時歷史，官方數值獨立比對、NBER USREC 與其餘7個未啟用來源（共7個，包含USREC）、完整模型校準、正式 vintage 回測。V15.2 QA 接續處理。
