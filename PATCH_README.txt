Macro Research V15.1g - Source repair and history coverage
基礎版本：已部署的 V15.1f。此包為增量 patch，保留其餘 V15.1f 檔案。
上傳至 Repository 根目錄：publish_web.py, official_us.py, official_tw.py,
official_market.py, test_web.py, sw.js。README 不必上傳。
Commit: V15.1g - Fix source parsing and extend BLS history

依據使用者 V15.1f health.json (2026-12-10T10:38:48.246261+00:00)
42 live / 56 total, 6 configured failures, 8 disabled.
1. FED delinquency: n.a. (case-insensitive) is missing, never zero. Unknown values fail.
2. DOL: linked labels, title/aria-label, alternate trailing-slash query page,
   form shape diagnostics; still requires national SA initial claims and Saturday dates.
3. Taiwan payroll: explicit manufacturing aggregate prioritized over total, bilingual
   header and numeric ROC year/month support, alternate official bulletin landing page,
   30s structural-source timeout and per-stage diagnostic. Actual ODS still unverified.
4. Taiwan population: up to three nonoverlapping 36-month requests, newest first;
   validates at least 24 months per segment, checks requested window, reports partial
   historical failures, and retains a validated resource fallback. No synthetic values.
5. BLS: current window retained, historical requests in windows <=10 years back to
   1970, cached separately, monthly refresh, failed attempt at most daily per window.
   Current observations take precedence. No interpolation, no vintage data claim.
6. health.json patch 15.1g, collection_summary (configured, disabled,
   failed_configured), history_warning for partial/failed historical fetches.
7. Service worker cache version 15.1g. No changes to economic classification rules,
   ETF logic, GitHub Actions or permissions. No API key required.

Verification performed locally: 45 Python unit tests, 8 JS test scripts, simulated
Chromium US/TW and mobile test all pass. Synthetic fixtures only. The runtime cannot
resolve external agency DNS; real DOL/MOI/DGBAS and BLS historical download formats
remain unverified. FED missing-token fix directly addresses reported error, but
live result not guaranteed. Do not interpret HTTP/download success as semantic QA.
USREC and other 8 disabled sources retain authorization controls. No source rights
bypass; no future-dated data; no change to vintage or historical backtest engines.
If all six configured failures are repaired: 48/56 live; TW 27/27. Not guaranteed.
Check deployed health.json patch, counts, reason_counts, collection_summary,
observation_period and history_warning. Report remaining errors for next repair.
