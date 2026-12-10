Macro Research V15.1d | 美國需求與就業領先指標補強

更新：覆蓋 Repository 根目錄 publish_web.py、official_us.py、test_web.py 三個檔案。
累積包含 V15.1a/b/c；不要改 .github、GitHub Pages、API Key 或其他設定。
Commit: V15.1d - Keyless Census and DOL demand indicators

新增 4 個原有序列 ID（不改 HTML 或分析模型）：
DGORDER：Census M3 官方歷史工作簿 AMDMNO，季調耐久財新訂單，名目百萬美元。
RRSFS：Census MARTS 季調零售及餐飲總額 / 同月 BLS 季調 CPI-U × 100；1982–84 年價格百萬美元；本地計算，不下載 FRED。歷史長度受 BLS 現有約10年窗口限制；最新一期可能因 CPI 發布較晚而落後名目零售。
ISRATIO：Census MTIS 官方調整後工作簿 Inventories to Sales Ratios / Total Business；不使用單一產業比率替代。
ICSA：DOL ETA 公開查詢表單 National / HTML，辨識季調初領失業救濟件數（原 UI 單位人，實際是申請件數），週六日期。約40年查詢窗口；實際覆蓋以結果為準。

官方來源：
https://www.census.gov/manufacturing/m3/historical/timeseries.html
https://www.census.gov/manufacturing/m3/historical_data/naicshist.pdf
https://www.census.gov/retail/marts/www/timeseries.html
https://www.census.gov/retail/marts/www/adv44X72.txt
https://www.census.gov/mtis/current/index.html
https://oui.doleta.gov/unemploy/claims.asp
https://www.bls.gov/developers/

使用原始官方資料；不變更 FRED/TWSE 公開發布核准清單。各組分開快取、失敗重試；無有效 CPI 不重新發布實質零售；不跨月對齊、不用未季調或其他產業資料替代。健康紀錄 reason_code: demand_m3_missing、demand_retail_missing、demand_mtis_missing、demand_claims_missing、demand_fallback_cache。

驗收：Actions build/deploy 成功後，無痕視窗查看
https://stevechengh.github.io/macro-research/data/health.json?v=151d
patch 應為 15.1d（version 仍為 15.0 以維持前端相容）。查看各 ID 的 state、source、observation_period 和 error。若 V15.1c 的 7 項及本次 4 項都取得成功，且之前來源維持正常，雲端 live 42/53、failed 11；否則以實際結果為準。

本地測試：python -m unittest test_reliability test_market_data test_vintage test_web，共 32 項通過。所有 8 組 test_*.js 通過（合成資料）。本地 DNS 無法解析外部來源，並未下載到真實 M3/MTIS 工作簿或 DOL 回傳；官方下載 URL 與 M3 欄位有文件支持，DOL 表單欄位與結果的實際 HTML 仍須 GitHub Actions 驗收，可能需要後續修正。不要把合成測試當作線上資料正確性或經濟模型績效驗證。
