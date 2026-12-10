Macro Research V13.0 — 總體經濟分析 / 金融市場與 ETF 研究
============================================================
安裝與啟動：關閉舊版 Python，解壓縮完整 ZIP，雙擊 start.bat，
或在該目錄執行 python start.py。瀏覽器應開啟 http://127.0.0.1:8765/。
Python 只用標準函式庫。不要關閉本機服務，不需付費 API Key。
直接開 HTML 可以查看介面及敏感度實驗室，正式資料更新需要本機服務。
ALFRED 既有嚴格回測仍需 FRED_API_KEY 環境變數。

操作：選美國或台灣 → 金融市場與 ETF → 更新市場資料。
美國：S&P 500、NASDAQ 綜合指數、BEA 名目企業獲利年增率、
2/10 年公債殖利率、高收益債信用利差、廣義美元、USD/TWD、WTI。
台灣：TWSE 加權股價指數、10 年美債及信用利差（跨市場）、
廣義美元、USD/TWD、WTI。黃金均為選用手動匯入。各國的宏觀證據使用原模型資料。
選擇 30/90/365 日；股價指數不含息，利率以百分點差，油價負基期不算百分比。
季度獲利增速不提供 30 天變動。每個圖表標記原始觀測日期；非即時報價。
台股指數採逐月查詢，365 日需更多月份。各月份失敗將停止區間統計，
已有舊資料會標記，不能當成最新資料。TWSE API 可能限流；不建議頻繁重試。

ETF：輸入上市代號（例如 0050），選近 3 或 12 個月，按取得上市收盤價。
本版僅提供 TWSE 上市類型代號查詢，不核實商品身分及類型；上櫃不支援。
未調整收盤價不能代表實際績效；配息或分割會改變價格。
可匯入含息總報酬指數（與指定 ETF 代號連結）或黃金美元/盎司資料。
CSV 格式：
  date,value
  2025-01-02,100
  2025-01-03,101.2
以上僅示範格式，非市場數據。請使用正數、正確日期、無千分位，並自行確認來源、
分割及配息再投資口徑。手動資料不會上傳，存於瀏覽器，可清除。
ETF 研究頁不提供買賣訊號，尚無自動含息、淨值、成分權重、費用、持股重疊或本益比。

互動實驗室：股價 = EPS × PE（相對變動相乘）、債券近似變化 = -修正存續期間 × 殖利率變動、
台幣報酬 = (1+美元資產報酬)(1+USD/TWD 變化)-1。均為使用者自行調整的假設，
不是預測或實際商品數據；未計凸性、信用、息收、避險及費用等。

資料來源：FRED https://fred.stlouisfed.org/ （SP500 僅價格指數，約十年日資料）
TWSE https://www.twse.com.tw/zh/trading/historical/fmtqik.html
TWSE https://www.twse.com.tw/zh/trading/historical/stock-day.html
ETF 風險 https://accessibility.twse.com.tw/zh/products/securities/etf/overview/introduction.html
公開網站再發布資料前需確認各序列及 TWSE 授權。本版只供本機研究，未部署 GitHub。

測試：node test_market.js；python test_market_data.py；各 test_*.js；
python test_reliability.py；python test_vintage.py。
python test_market_browser.py（需要 Playwright 與 Chromium；測試環境使用 /usr/bin/chromium，
Windows 請依本機瀏覽器調整執行路徑）。上述新市場引擎及既有 JS/Python 單元測試通過；
新市場瀏覽器雙國、資料匯入、敏感度、手機、舊台美頁面切換和斷線測試通過；
舊完整台美瀏覽器回歸另一次執行逾時，未宣稱全部通過。測試是合成資料，不是真實市場。
外部 FRED/TWSE 線上回應與欄位仍待在使用者網路端驗收，原有景氣模型歷史真實績效仍待驗證。
