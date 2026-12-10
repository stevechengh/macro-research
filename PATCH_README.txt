V15.1a data diagnosis patch
Extract these three .py files into the existing repository root (overwrite).
No API keys or configuration changes required.
Fix: exact indicator catalog (48 US series + 5 Taiwan groups).
Add BLS quarterly indices and short-term unemployment.
Health: patch, reason_counts, observation_count, series_ids.
16 Python tests + 8 JS test files passed using synthetic data.
Live data acquisition is not verified. BEA bulk downloads not implemented in this patch.
Keep the service version 15.0 for existing browser compatibility.
