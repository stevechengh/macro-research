Macro Research V15.1b — BEA 免 API Key 資料補強
適用：已部署 V15 / V15.1a 的專案。三個 Python 檔案覆蓋根目錄，README 本身不需上傳。
不需設定 Secrets，不需變更 GitHub Pages 或 workflow。FRED/TWSE 授權開關仍維持原值。
直接讀取 BEA NipaDataQ.txt / NipaDataM.txt，以明確 BEA account code 與頻率映射 18 個現有資料代號，貨幣數值預期為百萬美元並轉為十億美元；近端 GDP/PCE 量級及指數、儲蓄率檢查不符合則停止該資料，不猜測換算。保留原有選用 BEA API 路徑。
此為最新修訂值歷史資料，非歷史公布版本（ALFRED）。
完成合成測試：19 項 Python、8 組 JS。BEA 真實端點在建置環境發生 DNS 解析失敗，尚未驗證實際檔案內容、量級與觀測日期。
上傳後 Actions → 確認 build/deploy 成功 → 無痕視窗開啟 /data/health.json?v=151b，確認 patch=15.1b，觀察 bea_flat_missing、observation_period 與 series_periods。
若全部18項成功：13+18=31/53 雲端成功項目；美國首頁最多 26/43 已取得（分析有效性另計）。其餘 FED、Census、DOL、市場授權資料等待補強。
