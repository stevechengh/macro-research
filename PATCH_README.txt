Macro Research V15.3 — Economic Model Validation (incremental patch)
Baseline: V15.2 QA Verification Engine. 13 code/config files + this README.
Upload 12 root files into repository root; update .github/workflows/publish.yml in its ORIGINAL directory (do not put publish.yml at root). Keep all other files. No API keys. Do not upload cache or _site.
Commit: V15.3 - Retrospective model validation and snapshot archive

What this release does:
- data/model_validation.json: runs the EXACT embedded Theory/Historical/Calibration engines against QA-eligible published series. No synthetic source values in production. Taiwan official NDC peak/trough retrospective labels (1996–2023-04, peak exclusive/trough inclusive). US next-quarter real GDP negative QoQ proxy; NOT official recession. Model abstentions are separately counted and penalized in balanced accuracy. Chronological expanding training folds, disjoint test windows, training target before split; no changes to live parameters. Fixed k=2 and simple baseline are reported. Results on revised history with estimated release lag are exploratory, not point-in-time predictions. NDC inputs and labels overlap. Thresholds are engineering screens, not optimized or proven. US official labels and genuine point-in-time tests remain BLOCKED.
- QA adds model evaluation results and four dated official reference values (TW score, CPI YoY, GDP YoY, PMI); not full independent verification.
- ICSA: official dated PDF reports plus current release, explicit date/SA/identity checks, overlap and contiguous tail validation. Documented historical revision only with explicit old/new values + another matching week. Mixed vintages and provenance recorded. pdftotext optional (already on many Ubuntu runners); no bypass of stale policy. Missing PDF, mismatch, or gap retains old history. PDF layout verified against public reports; real download/parse pending deployment. No embedded observations used as fill.
- Actions workflow adds separate data-only snapshot artifact with 30-day retention, subject to repository policy/storage. Failure doesn't block deployment. No raw cache or keys. No retroactive archive, no long-term durable store; archive_configured stays false, vintage mode disabled. Download/retain artifacts separately for long-term research. First artifact starts after deploy.
- QA panel shows model results and report link. Service worker cache 15.3.

Verification: 81 Python unittest cases, 9 JS regression suites, intercepted US/TW mobile browser tests passed. Synthetic cases deliberately test errors and missing data. Container DNS prevents live official download and actual website series inspection. Real performance, PDF extraction on GitHub, real HTTPS/PWA and artifact retention must be verified online. No economic forecast accuracy claimed.
After both build and deploy succeed, inspect the same patch/generated in:
https://stevechengh.github.io/macro-research/data/health.json?v=153_01
https://stevechengh.github.io/macro-research/data/qa.json?v=153_01
https://stevechengh.github.io/macro-research/data/model_validation.json?v=153_01
Check GitHub Actions Artifacts: macro-snapshot-<run_id>-<attempt>.
