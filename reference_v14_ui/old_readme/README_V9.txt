Macro Research V9.0｜總體經濟分析：經濟傳導研究
================================================
快速使用
1. 關閉舊版 Python 視窗，解壓縮完整 ZIP，雙擊 start.bat（Python 3.10+）。
2. 瀏覽 http://127.0.0.1:8765/，左上角選美國或台灣，等資料更新完成。
3. 今日總覽的「經濟變化會影響什麼？」可直接開啟研究路徑；也可由側欄「經濟傳導」進入。
4. 選擇路徑，點選任一節點或上一／下一步；播放解說會依序切換節點（動畫關閉時使用手動操作）。
5. 展開「數據與計算依據」查看序列、期間、來源、擷取時間；可匯出當前路徑 JSON。圖表顯示所採用的轉換後指標，而非所有歷史原始數值；完整原始資料仍可用原有資料頁／匯出功能。

八條路徑（各五節點）
US：需求減速與就業風險、投資與生產力成長、利率與金融緊縮、復甦與需求反彈。
TW：外需出口與產出、內需減速與就業、銀行融資與需求降溫、領先訊號與景氣回升。

計算規格
- 只使用本次有效、非過期、最新期別可成功轉換的資料；更新中／預覽／舊快取不執行當期證據判斷。
- 季資料：前一季。月資料：三個月前（須連續四筆）。週資料：最近四週平均 vs 前四週平均（須連續八週）；日資料：前20筆觀測，跨度不得逾45天。
- 使用原本資料序列的 level 或 yoy 轉換方式，台灣已是年增率的資料不再換算。百分比之差為百分點，不是百分比變動。
- 方向符合：非零變動的符號等於該節點預設的方向；方向相反：符號相反；持平：絕對變動小於 1e-8；資料不足：缺資料、逾期、比較窗口缺漏等。
- 節點有符合及相反證據即標示訊號矛盾；其他情況若存在未知，標示資料不足；不忽略反向訊號。相鄰節點全部方向符合才檢查期間是否對齊，並明示不是因果識別。
- 門檻及比較窗口是本工具的描述性研究設計，尚未做真實數據校準。沒有估計因果係數、傳導時滯、預測機率或統計顯著性；動畫是教學，不表示已觀測到時間上的因果順序。
- 台灣利率用新承做放款利率，非央行政策利率；外銷訂單動向非訂單金額；設備進口非半導體產值。台灣所得、政策利率、匯率等仍需補充。
- 國別切換維持獨立資料。台美跨國傳導研究留待 V12。

政策傳導參考
Federal Reserve: https://www.federalreserve.gov/aboutthefed/fedexplained/monetary-policy.htm
中央銀行：https://www.cbc.gov.tw/tw/cp-2172-106398-8579e-1.html

保留 V8 研究模型與歷史驗證，未修改原有景氣分類規則與校準參數。舊版 README 為歷史版本參考。index.html 為自包含前端，新增 causality_engine.js、causality_ui.js、causality_section.html、causality.css 供原始碼維護；修改後須同步嵌入 index.html。Python 本機服務版本已升為 9.0。

測試
node test_causality.js / node test_engine.js / node test_backtest.js / node test_calibration.js
python -m unittest test_reliability test_vintage
python test_browser_mock.py / python test_causality_browser.py
瀏覽器測試為合成資料及模擬網路，需 Playwright 及 Chromium，建置環境使用 Linux /usr/bin/chromium。實際 FRED、台灣官方資料擷取及真實歷史回測仍待使用者實機驗收。單一 HTML 無本機服務時可閱讀理論及動畫，不會假造當期經濟結論。GitHub Web Edition 尚未部署。
