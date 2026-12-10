Macro Research V15.1f | Financial market and ETF research
適用原 V15.0 / V15.1a–e，累積修正。GitHub Pages、Actions 設定不變，不需 API Key。
將 ZIP 內除 PATCH_README.txt 外全部檔案上傳至 Repository 根目錄（不是 web/），同名覆蓋。official_market.py 為新增必需檔案；若尚未上傳 e 版，official_tw.py 也是新檔案。
Commit: V15.1f - Keyless market data and ETF comparison
Actions build/deploy 成功後，無痕視窗開啟 data/health.json?v=151f，確認 patch=15.1f。服務相容版號仍為 15.0。若版本未更新，請檢查部署紀錄及快取。

本次自動擷取：
- DCOILWTICO：EIA Cushing WTI Spot Price FOB，美元/桶，日資料。保留負油價；不以跨週缺值補值。來源 https://www.eia.gov/dnav/pet/hist/RWTCD.htm
- DRBLACBS：Fed 全體商業銀行季調工商貸款逾期率，百分比，季資料。
- DRCLACBS：Fed 全體商業銀行季調消費貸款逾期率，百分比，季資料。
  來源 https://www.federalreserve.gov/releases/chargeoff/delallsa.htm
  逾期率非沖銷率，亦非債券信用利差。
- 兩個來源分開快取，缺資料/解析失敗時不製造替代數值。來源回退到舊快取時不作當期判斷。
- EIA 與 Fed Board 公開資料使用政策：https://www.eia.gov/about/copyrights_reuse.php；https://www.federalreserve.gov/disclaimer.htm

金融市場與 ETF：
- 在既有 CSV 匯入選單新增 SP500、NASDAQCOM、TAIEX 及高收益債信用利差；黃金及 ETF 含息序列保留。只能匯入自己有使用權的資料，不會上傳到 GitHub。手動來源未經獨立驗證，不替代核心總經模型的正式資料。
- ETF 比較：逐檔輸入代號並匯入 TWD 含息、分割調整總報酬指數，CSV 表頭 date,value，日期 YYYY-MM-DD，至少兩筆正數。選擇 2–6 檔，確認口徑相同，選 30/90/365 日後比較。以共同觀測日期、同一基準100計算，不足期間/缺漏日期停止比較，不填補報價。最大回撤只用共同觀測日，可能低估完整日資料的回撤。不是官方績效或投資建議。
- 不會自動公開 S&P 500、NASDAQ、ICE 高收益債利差、黃金、TWSE ETF 價格、NFCI 等尚未核實適用再發布許可的資料。TWSE 仍須原有授權設定。提供 NFCI、NBER 及 ETF 官方外部連結；NBER 歷史回測自動資料仍未完成。未新增 ETF 成分股/權重、費用、淨值、實際估值等自動來源。
- 其餘尚缺來源包括人口、工作年齡人口及消費信心等；不是全部資料已完成。金融價格授權與真實模型回測須另行驗收。

測試：40 項 Python unittest、8 組 JS 測試、Chromium 雙國靜態子路徑及手機版模擬（含 ETF 比較）通過。全為合成測試，EIA/Fed 實際下載因建置環境 DNS 無法驗證，GitHub Actions 上線需核對資料欄位/日期/數值及 health.json。若前面 c/d/e 版本未實機驗證，這次一起驗證。PWA 真實 HTTPS 裝置仍待驗收。
預期：若 a–f 所有新增來源均成功且無授權資料額外啟用，live 48/56，failed 8；實際以 health.json 為準。
