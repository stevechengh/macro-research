總體經濟分析 V6.0 — Visual Research Edition
獨立研究原型（非官方景氣判定，研究規則尚待真實回測）

快速開始：完整解壓縮 ZIP，Windows 雙擊 start.bat，或 python start.py。
Python 3.8+ 標準函式庫，不需 pip。服務只監聽 127.0.0.1:8765。
每日報告、43 個經濟序列、V4 的 25 條規則、研究圖表及自動更新皆保留。
開啟後先更新資料，再到「歷史景氣驗證」，選情境或月份，按執行。
單檔 HTML 可直接開啟，但瀏覽器 CORS 可能擋住資料擷取，建議使用本機啟動。

A. FRED 修訂值探索性回看（不需要金鑰）
- 使用本次更新取得的 FRED 或標示來源的 DBnomics 鏡像；舊快取不當成正式回測。
- 每個月末只使用已完結且滿估計發布延遲的觀測值：Q45天/M30天/W7天/D1天。
- 發布延遲是假設；修訂值包含後來資訊，不能稱為無前視偏差。
- 預設 1990 起，圖表仍維持 5/10/20/40 年切換。

B. ALFRED 歷史版本（需要免費 FRED API Key、本機 Python）
1. 到 https://fred.stlouisfed.org/docs/api/api_key.html 申請金鑰。
2. 在解壓縮資料夾開 PowerShell，執行：
   $env:FRED_API_KEY = '你的金鑰'
   python start.py
3. 等待資料更新，切換「ALFRED 當時版本」，選時間範圍及執行。
金鑰只在本機 Python 環境變數與官方 HTTPS API 請求中使用；不放 HTML、不寫匯出檔。
請勿把金鑰提交 Git 或分享。關閉 PowerShell 後本次設定結束。
ALFRED API 第1版 realtime_start/realtime_end 歷史有效區間，逐月選取有效版本，分頁讀取。
沒有歷史版本時保留未知，絕不使用今日修訂值補入；部分序列早期無檔案，長期資料亦可能不足。
API 請求數及回應大小依期間與序列而異，遇到逾時或缺資料會顯示錯誤，停止後可縮短期間重跑。
停止按鈕中止瀏覽器請求及重播，已送出的本機上游請求可能仍須等到返回或逾時。

驗證定義：
- 每個完整月末獨立重播 V4 規則，不調參、沒有使用 NBER 作為模型輸入。
- USREC 為事後認定的衰退／非衰退標籤（最新值可能事後調整）。
- 預警 = 衰退候選 OR lateRisk OR D01；C級工具規則，非作者公式。
- 預警命中：當月或後續6月有衰退；全部非衰退才算誤報；資料不全則右設限。
- 事件提前量：前6月至衰退結束內首次預警與衰退開始的月差。
- 衰退分類精確率、辨識率、覆蓋率分開呈現；未知不算成功也不算錯誤。
- 復甦候選只觀察衰退結束後12月，不將 NBER 當成四階段或12次階段真值。
- 歷史 ISM PMI 未接入，B03 未知；不回填目前的手動 PMI。
- 逐月25條證據及來源可匯出 JSON。未執行真實資料前不提供績效結論。

開發及測試：
node test_engine.js
node test_backtest.js
python -m unittest test_vintage.py
HTML 已內嵌 theory_engine.js、backtest_engine.js、backtest_ui.js；外置檔案供開發及測試。
修改外置 JS 後須同步 HTML 中對應區塊。瀏覽器測試採合成資料（72月、事件卡片、證據、選月）。
此建置環境外部 DNS 無法連線，真實 FRED/ALFRED 端對端與歷史績效尚未驗證。
原著七大指標／四大現象、投資急降10% 定義與次階段精確公式仍需核對；不保證投資收益。

來源：
https://fred.stlouisfed.org/docs/api/fred/series_observations.html
https://fred.stlouisfed.org/docs/api/fred/realtime_period.html
https://fred.stlouisfed.org/series/USREC
https://smart.businessweekly.com.tw/Books/detail2.aspx?id=7000770
https://smart.businessweekly.com.tw/Reading/IndepArticle.aspx?id=6001211

V6 視覺改版：首頁與研究頁分離，新增景氣循環教學播放（不是模型位置）、動畫開關與 reduced-motion 支援、可切換曲線圖例、最新值/前一筆變化及圖表解讀。保留 V4 判斷規則、V5 回測方法，沒有自動調參。V6 使用新的瀏覽器快取名稱；首次開啟會重新抓取資料，手動 PMI 需重新輸入。
