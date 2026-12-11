Macro Research V15.3a — Model Reliability & Calibration
Base: V15.3 (apply all previous patches first). Upload/replace the following ten files at repository root in one commit:
backtest_engine.js, model_validation.js, model_validation.py, publish_web.py,
index.html, sw.js, test_backtest.js, test_model_validation.js, test_web.py, test_static_browser.py
Do NOT upload this README. No workflow, API key, or configuration change.

Changes
- Historical revised/vintage context freshness uses period end; release lag Q45/M30/W7/D1 unchanged, live freshness and QA gates unchanged. Actual release dates/vintages are still not known for all historical observations.
- Unknown reason per labeled decision: core data unavailable/period mismatch/gate not met, mixed/rules not met, missing anchor/state; selected and candidate statuses; unavailable series diagnostics distinguish no series, not available as of date, stale, missing transform base, gapped/short history. These are diagnostics, not proof of a unique causal root cause. Candidate evidence includes values and dates for unknown periods; error examples include evidence.
- Research-only binary contraction risk candidate: four equally weighted domains, at least three observed domains, each domain averages available component signals; fixed grid thresholds 0.4/0.5/0.6 and abstention margins 0.05/0.15, choose using training only. Score is not a probability, and does not replace four-phase live model. Missing components are not zero. Mixed or insufficient evidence may abstain.
- All holdout folds, including blocked calibration folds, are included in denominator. US target release lag estimated at 45 days after target quarter end; TW label timing remains retrospective. Compare frozen K2, calibrated K1–3, evidence candidate, baseline, paired sample metrics and all-sample recall/accuracy with unknowns in denominator. Rule audit uses contraction target (growth inverse) only as association, other rules activation counts; no causal claim.
- Existing model_validation.json (schema 2) adds candidate_model, diagnostic_summary, diagnostic_rows, rule_audit, engineering_targets, candidate_error_examples. GUI exposes key metrics and fixed-model unknown reasons. QA adds candidate US/TW checks; no automatic deployment of candidates. Existing official sources unchanged.
- Tests: 81 Python unit tests, 9 JavaScript test scripts, mock browser US/TW pass. Synthetic fixtures verify quarter-end age and no early release, candidate training isolation, abstention, blocked-fold accounting and diagnostics. Actual historical model metrics must be computed on GitHub. No claims of actual empirical improvements yet.
- Not fixed: ICSA PDF 403/stale, official US recession labels not enabled, true point-in-time vintages, actual archive upload, full source identity and report/market verification. Existing restrictions retained.

After deployment, check patch 15.3a and matching generated times:
https://stevechengh.github.io/macro-research/data/health.json?v=153a_01
https://stevechengh.github.io/macro-research/data/qa.json?v=153a_01
https://stevechengh.github.io/macro-research/data/model_validation.json?v=153a_01
Commit: V15.3a - Historical freshness and candidate model reliability
