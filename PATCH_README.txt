Macro Research V15.1e | Taiwan structural economic data
======================================================
適用原 V15.0 / V15.1a–d，累積美國資料修正。GitHub Pages 與 workflow 設定不變，不需 API Key。

部署：解壓後將以下 9 個檔案上傳至 repository 根目錄（不是 web/），同名覆蓋；official_tw.py 是新增檔案。PATCH_README.txt 不必上傳。
  publish_web.py
  official_us.py
  official_tw.py
  reliability.py
  web_config.json
  index.html
  multi_cycle_engine.js
  test_web.py
  test_static_browser.py
Commit: V15.1e - Taiwan structural data and series audit
Actions build/deploy 成功後，用無痕視窗打開 data/health.json?v=151e，確認 patch=15.1e，首頁雲端快照也顯示 patch。服務相容版號仍為 15.0。

新增自動來源（線上待驗證）
- tw/population.json: TW_POP_DIRECT, TW_WORKAGE_DIRECT 原始戶籍人口人數（前端計算年增率）；TW_OLD_SHARE 65歲以上占總人口百分比；TW_DEP_RATIO (0–14+65歲以上)/15–64*100。MOI 14224 官方歷史月資料查詢；排除年度、縣市、性別分列、未結束月，檢查全國量級及年齡加總。若查詢回傳版面不同或不足24月，拒絕發布。資料是戶籍人口非實際勞動力。
- tw/productivity.json: TW_PROD_DIRECT 主計總處薪資與生產力統計月報表20，製造業受僱者按產量勞動生產力原始指數；前端算年增率。
- tw/hours.json: TW_HOURS_DIRECT 月報表5，製造業受僱員工每人每月總工時（小時），前端算年增率。非總體工時。
- tw/exp.json: 新增 TW_GOV_DIRECT，原本的 GDP 支出 XML 中明確標示實質年增率的政府消費，不含全部政府投資，不再換算年增率。
- 月報動態尋找最新已結束月份的官方 ODS 表，解析嚴格，排除年度列；不使用 PDF OCR、不拼接不同基期的指數。

來源：
https://data.gov.tw/dataset/14224
https://www.stat.gov.tw/News_Content.aspx?n=2723&s=105081
https://data.gov.tw/dataset/6801

台灣既有20項 + 新增7項 = 27個研究序列，尚非全部可用。health.json 新增 taiwan_series_audit：逐項資料頻率、預期原始單位、筆數、首末期、缺漏期數、近期觀測與已結束期別、合理範圍異常數（有限度檢查）。各資料集亦有 missing_series。這些是格式/合理性診斷，不能取代官方數值核對。有效自動來源優先於 CSV 手動備援；缺少同比基準的最新月份不再標示有效。長期比較需完整兩段資料，不足則停止分類。

驗收：37項 Python unittest、8組 JS engine、Chromium 模擬靜態子路徑與手機雙國測試通過。測試只用合成資料。建置環境 DNS 不能連線 MOI/DGBAS，實際 CSV/ODS 格式、歷史長度、數值及授權適用情況需 GitHub 線上驗證。現有20項也尚未逐筆與原始來源核對。出口商品明細、對美出口、AI專屬需求、完整台灣產業統計不在本版完成範圍。
如果全部 V15.1c/d 和新台灣三組來源成功，雲端快照預期45/56組（不含另外啟用市場代號），原 exp 已存在；此非保證值。台灣首頁最大27/27，有效數可能因過期或缺少同比而較低。
