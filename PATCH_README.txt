Macro Research V15.2 — QA Verification Engine
Base: deployed V15.1j. Upload these 9 files to the existing repository root:
  official_us.py
  source_diagnostics.py
  publish_web.py
  qa_engine.py (new)
  qa_checks.js (new)
  index.html
  sw.js
  test_web.py
  test_static_browser.py
This README is for reference only. Keep all existing repository files, workflow, and configuration.
Commit: V15.2 - Add automated QA verification and claims freshness separation
After successful Actions deployment, inspect data/health.json and data/qa.json. Both must have patch 15.2 and matching generated timestamps. QA is regenerated on each build. No additional API key or package required (Python and Node already used by Actions).
ICSA: preserve structurally validated historical rows even when the current observation is stale. Attempt a shorter official query when needed; combine only with exact overlapping values and continuous new weeks. Keep 21-day threshold and dated official release floor. Current decision remains blocked if stale. No hardcoded data inserted. History-only eligibility does not replace backtest sample or label requirements.
QA-01: published structure, metadata, freshness and three dated reference observations, not full independent source/unit validation.
QA-02: published spread and population relationships; selected growth calculations (embedded JS vs Python reference); synthetic missing-data, weekly average, correlation and deflation cases. Real raw-input deflation is not independently verified.
QA-03/04/06: run existing synthetic engine regression suites; empirical economic calibration, real ETF validation, and point-in-time backtesting remain incomplete/blocked.
QA-05: end-to-end report consistency remains NOT_TESTED.
QA-07: static artifact checks; deployed HTTPS, real PWA and actual schedule remain NOT_TESTED.
QA is diagnostic, not a blanket deployment block. Explicit structural and selected derived-data gates are exposed; overall INCOMPLETE is expected. Do not confuse historical reading eligibility with model/strategy certification.
Local validation: 77 Python unit tests, 8 JS regression scripts, synthetic Chromium US/TW mobile test, deliberately corrupted calculation detection. No live official download or deployed HTTPS acceptance claimed.
