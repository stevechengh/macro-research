Macro Research V7.0 — Data Reliability / 美國與台灣

【啟動】
1. 先關閉 V6 的 Python 視窗（避免 8765 埠衝突）。
2. 完整解壓縮，不要直接在 ZIP 中執行。
3. 雙擊 start.bat，或在 PowerShell 執行 python start.py。
   Python 3.8+，標準函式庫，不需 pip。請保留終端機開啟。
4. 瀏覽器 http://127.0.0.1:8765/ 。左側選「美國」或「台灣」。
5. 左側「資料診斷」查看失敗原因、最後成功抓取時間、觀測日期及筆數；
   可重試失敗／過期項目或匯出診斷 JSON。

【資料可靠性】
- 美國保留 V6 的 43 個 FRED 序列、理論判斷、動畫、歷史驗證。
- 台灣獨立資料面板：20 個候選序列、5 組官方資料來源，依可解析欄位呈現。
- 台灣以領先、同時指標的同月變化提供方向性研判，另顯示 GDP、景氣分數、PMI、CPI 等。
- 台灣未套用美國 25 條研究規則或 12 階段，也未提供台灣歷史回測；仍需獨立驗證。
- 每個來源最多兩次下載嘗試。10 分鐘內成功的本機快取可重用；失敗回退至上次成功快取。
- 快取儲存於 cache/，不會把失敗內容覆蓋成功資料；舊快取可畫圖，但不進入當期判斷。
- 檢查觀測日期、有限數值、重複衝突值、FRED CSV 標頭；台灣採嚴格欄位比對。
- 觀測期限為研究用保守門檻：日15天、週28天、月90天、季180天。並非實際發布日。
- 不使用不明外部 CORS Proxy，不停用 TLS/SSL 憑證檢查。
- V7 美國本機路徑只採官方 FRED CSV 及成功快取，暫停原瀏覽器直接抓取及第三方鏡像回退，避免長時間等待和來源混淆。
- 每次啟動及每小時更新；「重試失敗／過期項目」會跳過有效項目。
- 單一 HTML 可以查看介面（美國可按介面預覽），但若未經本機服務或未來雲端發布，不會自動取得新資料。GitHub Pages/Actions 尚未部署。

【台灣來源】
國發會 景氣指標及燈號 https://data.gov.tw/dataset/6099
國發會 PMI/NMI https://data.gov.tw/dataset/6100
主計總處 國民所得統計 https://data.gov.tw/dataset/6799
主計總處 GDP及支出 https://data.gov.tw/dataset/6801
主計總處 CPI https://data.gov.tw/dataset/6019
來源的原始檔案下載網址寫於 reliability.py。未辨認欄位會顯示缺漏，不會自行填值。
部分 GDP 支出欄位名稱、型別及國發會 ZIP 內部格式尚未對實際檔案完成核對，需實機驗收。

【測試】
python -m unittest test_reliability.py test_vintage.py：7 項通過（合成測試）。
node test_engine.js、node test_backtest.js：既有合成測試通過。
HTML 內嵌 JavaScript 通過 node --check。test_browser.py 為選用 smoke test，需要 Playwright 和 Chromium；本建置環境瀏覽器阻擋 localhost，尚未完成瀏覽器端對端驗證。
外部 DNS 無法連線，未實際下載 FRED、ALFRED 或台灣原始檔；不能聲稱已驗證線上資料或真實景氣績效。
V6 歷史回測方式請參考 README.txt；本版未改變美國模型規則。

【後續】V8 理論校準；台灣正式景氣模型、台美比較、進階動畫及雲端部署仍待實作。
