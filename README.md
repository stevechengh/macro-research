# Macro Research V15.0 — 總體經濟分析 Web Edition

美國／台灣總體經濟研究平台。保留 V14 的三種閱讀模式、景氣判斷、歷史驗證、經濟傳導、多重循環、情境推演、台美連動與市場研究；新增靜態網頁發布、手機專屬導覽及 PWA。模型仍為研究原型，不是官方判斷、投資建議或已驗證的預測模型。

## 1. 最快的 GitHub Pages 安裝方法

1. 解壓縮整份 ZIP；新建 GitHub repository `macro-research`，若用免費 GitHub Pages，通常選 Public。**公開 repository 與網站內容對外可見；不得上傳個人持股、公司資料或金鑰。**
2. 使用 GitHub Desktop、Git 或 GitHub 網頁將解壓縮後的 `Macro_Research_v15` 內部內容上傳到 repository 根目錄（包括隱藏的 `.github/workflows/publish.yml`）。不要只上傳 index.html，也不要多包一層資料夾。預設分支 `main`。
3. 在 GitHub repository 的 `Settings → Pages → Build and deployment → Source` 選 **GitHub Actions**。
4. 建議先設定 BEA API Key，見下一節。若未設定，網站仍會部署並擷取 BLS 及台灣公開資料，但美國 GDP、消費、投資等未必有資料。
5. 點選 `Actions → Macro Research - update and deploy → Run workflow → main → Run workflow`。若首次出現啟用 Actions 提示，先啟用。查看 build/deploy 執行紀錄；成功後 `Settings → Pages` 顯示網站網址。格式為 `https://<你的 GitHub 帳號>.github.io/macro-research/`（以實際顯示為準）。
6. 後續每 4 小時（UTC 00:17/04:17/08:17/12:17/16:17/20:17，台灣時間仍為同一組時刻但順序位移）排程擷取；工作流程也能手動啟動。GitHub 排程可能延遲，不是即時報價。公開 repo 長期沒有活動時 GitHub 可能停用排程，須重新啟用。

若已有 Git for Windows，可先在 GitHub 建立空 repository（不要預建 README），解壓縮後進入專案根目錄，PowerShell 執行：

```powershell
git init -b main
git add .
git commit -m "Macro Research V15 Web Edition"
git remote add origin https://github.com/你的帳號/macro-research.git
git push -u origin main
```

GitHub Pages 使用官方 configure-pages / upload-pages-artifact / deploy-pages 工作流程；只發布 `_site` 的必要檔案，不會公開 Python 程式中的環境變數或 Actions 快取。repository 本身若設定 Public，原始碼仍然公開。官方說明：https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages

## 2. 資料來源及授權設定（重要）

### 預設自動執行

- 台灣：國發會景氣指標及燈號、PMI/NMI；主計總處 GDP、支出及 CPI。原始資料來源沿用 V14；資料集及授權參考 https://data.gov.tw/dataset/6099 、 https://data.gov.tw/dataset/6100 、 https://data.gov.tw/dataset/6799 、 https://data.gov.tw/dataset/6801 、 https://data.gov.tw/dataset/6019 、 https://data.gov.tw/license 。來源欄位辨識失敗時不會猜測數值。
- 美國：直接 BLS 公開 API v1，非農就業、失業率、CPI、核心 CPI（10 年範圍；不需 Key）。來源：https://www.bls.gov/developers/ 。

### 建議先設定：BEA 官方免費 API Key

前往 https://apps.bea.gov/API/signup/ 申請 BEA API Key。取得後，在 GitHub repository 的 `Settings → Secrets and variables → Actions → Secrets → New repository secret`，名稱 **BEA_API_KEY**、值為取得的 key。重新 Run workflow。雲端程式會請求 BEA NIPA 1.1.6、2.8.6、2.8.4，嘗試提供實質 GDP、季度／月度消費、投資、進出口、政府支出、耐久財／服務消費與核心 PCE 價格指數。資料單位與欄位必須通過驗證才發布。BEA API 指南及申請入口：https://apps.bea.gov/API/swagger/index.htm 。金鑰不進入 HTML、JSON、原始碼或公開工作流程紀錄；不要將 key 寫入檔案。API 實際欄位尚待部署後驗收。

### FRED 與 TWSE 額外資料：不預設公開

FRED 條款有軟體開發、快取、資料使用及第三方權利限制，尤其 API 另有限制。不能因為可免費下載就直接重新發布。使用前請檢查 https://fred.stlouisfed.org/legal/ 並取得適用的許可。若無法確認許可，保持未啟用；優先採用原始機關的公開 API。`web_config.json` 中的 FRED 清單僅為候選，不代表已完成授權審查。

取得適用許可後，才在 `Settings → Secrets and variables → Actions → Variables` 建立 `FRED_APPROVED_SERIES`，值為明確獲准序列的逗號分隔清單（例如 `GDPC1,PCECC96,GPDIC1`，此僅為格式示例，非授權確認）。只有所有候選序列皆確認可用才填 `APPROVED_CANDIDATES`。若未設置則不抓取 FRED；已取得的 BEA/BLS 同口徑資料優先。S&P 500、NASDAQ、ICE 信用利差、密西根信心及其他不在候選清單的資料不預設公開。公開建置不呼叫 FRED/ALFRED API，也不接受公開 API Key。

TWSE 收盤價同樣需要確認公開再發布權限。取得許可後，在 Variables 加入 `TWSE_APPROVED_SYMBOLS`，值為 `web_config.json` 中獲准代號的逗號分隔清單（格式例如 `TAIEX,0050`）；缺省不抓取或發布交易資料。網站 ETF 價格查詢僅限已預先發布的代號和最近 13 個月份。若未啟用或不在清單，請使用本機服務（在適用授權下）或匯入未核實含息指數 CSV。未調整價格不等於總報酬。黃金仍需手動 CSV。若撤回公開許可，清除變數並重新發布，亦應依 GitHub 的 cache/artifact 管理功能刪除舊快取及先前包含該資料的 artifact；先前已下載的資料無法由伺服器撤回。

## 3. 每日更新與故障保護

- `publish_web.py` 呼叫官方來源、驗證並按序列產生 `data/us/*.json`、`data/tw/*.json`、`data/market/*/*.json`；所有時間皆保留原始擷取日期。
- `data/health.json` 顯示此次快照生成時間、成功、失敗及舊快取數量（計數為來源檔，不是全部經濟指標）。
- GitHub Actions 以 cache 保存先前有效資料（平台可能清除快取；不承諾永久留存）。資料更新失敗則保留上次成功數值，狀態 `fallback_cache`，不參與當期判斷。快照超過12小時或觀測期過舊也排除當期判斷。缺資料不代表衰退。
- 網站「更新資料」只是重新讀取最新已發布快照；不是立即啟動 GitHub Actions。若要立即重新抓來源，從 GitHub Actions 手動執行。
- 輸出內容為同站相對路徑，不需要 CORS 代理或本機 Python。瀏覽器端仍執行原有 JavaScript 分析引擎。

## 4. 手機使用

iPhone：Safari 開啟正式 HTTPS 網址 → 分享 → 加入主畫面。
Android：Chrome 開啟正式 HTTPS 網址 → 選單 → 安裝應用程式／加到主畫面（依裝置及瀏覽器版本）。若出現安裝提示可使用網站「更多 → 加入手機主畫面」。

頂部選擇國家；底部固定首頁、景氣、台美、市場、更多。更多包含完整研究頁面、深淺色、動畫、更新及安裝選項。圖表可按放大，在手機上水平滑動；若 SVG 資料點提供 title，可點選顯示資料點。不是所有曲線都有可點選資料點，原有圖表也仍保留。

Service Worker 使用相對 scope、網路優先及離線備援。初次開啟須連線；已訪問頁面的歷史快取可在離線時顯示，離線狀態不計入當前景氣。瀏覽器清除網站資料或系統回收快取後須重新連線。實際安裝及 iOS/Android 離線流程尚待驗收。

## 5. 網頁版與本機版的功能差異

- 網頁版不需要 Python，修訂值探索性回看、校準、圖表、推演、三種閱讀模式與市場敏感度運算均保留；需具備對應的有效資料。不能即時呼叫 ALFRED；嚴格歷史版本模式已停用。官方 NBER 衰退序列未獲許可時，美國歷史回測可能無法執行；台灣歷史基準仍保留。台灣生產力、人口、政府消費等直接序列及 ETF 含息資料仍需 CSV。
- 本機版本：解壓縮後雙擊 `start.bat` 或 `python start.py`（Windows，Python 3.10+ 建議）。127.0.0.1:8765 的本機 API 與 V14 類似；應遵守資料來源條款。可依既有說明設定本機 FRED_API_KEY（不應公開）。本機不註冊 PWA，避免與網站快取互相干擾。
- 單獨開啟 HTML 是介面預覽，不含真實資料，也不能使用 GitHub Pages 同站 JSON 或 PWA。請以正式網址為日常入口。

## 6. 測試與專案檔案

- `index.html`：完整可執行前端，內嵌各研究引擎、UI 及 V15 adapter；**此檔為正式網站入口與唯一前端執行來源**。
- `.github/workflows/publish.yml`：自動更新及部署。
- `publish_web.py`、`official_us.py`、`reliability.py`、`market_data.py`：雲端資料處理與授權候選清單 `web_config.json`。
- `manifest.webmanifest`、`sw.js`、圖示：PWA。
- `reference_v14_ui/`：舊版分離 UI/CSS/section 的維護參考，不是網站執行入口；引擎的獨立 JS 檔仍在根目錄用於測試。
- `python publish_web.py --empty`：建立無真實資料的 `_site`，不連線、不填入示意資料。`python -m http.server 8000 --directory _site` 可在一般電腦本機預覽靜態網站。
- `python -m unittest test_reliability test_market_data test_vintage test_web`：14 項單元測試。`node test_engine.js` 等 8 組 JavaScript 測試。
- `test_static_browser.py`：使用合成 fixtures 的 Chromium 測試，需 Playwright 與 Chromium，模擬靜態子路徑及離線回應；不是實際部署驗收。

### 目前驗收結果

8 組舊版 JS 測試、10 項舊版 Python 測試、4 項 V15 Python 測試、US/TW 手機尺寸的靜態路徑／國別／放大圖表／離線回應模擬測試已通過。真實 HTTPS 導覽受建置環境政策阻擋，PWA Service Worker 的真實安裝及 iPhone/Android 測試尚未完成。GitHub Actions 未在你的 repository 實際執行，FRED/BLS/BEA/TW 官方來源的真實網路連線、欄位、歷史預測績效均尚待驗證。沒有任何合成資料會由正式工作流程發布。

### 部署後驗收清單

1. Actions build/deploy 綠色；Pages 網址 HTTPS 可開。
2. `data/health.json` 生成時間有更新，資料診斷顯示每一項成功或具體錯誤。
3. BLS、BEA（設金鑰後）與台灣資料觀測日期及官方數值逐項核對。
4. 美國、台灣雙國首頁與研究頁面正常，缺資料不誤判；切換三種閱讀模式。
5. iPhone/Android 加到主畫面；開啟後再斷網，確認歷史快取標註且不判當期景氣；復網後更新。
6. 手動 Run workflow，確認新快照生效；確認上一次的資料失敗時保留且標為舊。
7. 取得足夠真實資料後，再進行歷史模型、回測、情境預測與相關性研究的正式驗證。
