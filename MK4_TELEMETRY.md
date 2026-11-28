# MK-IV-B: offline telemetry quality audit

The first locally decoded record was reported to contain 3893 samples and a flyTime range of 0 to 389.4. These are historical aircraft records, not live telemetry.

Run telemetry_quality.py with a decoded DJI CSV path. Optionally supply --output to save a new JSON aggregate report under recordings/telemetry_lab/decoded. Existing outputs are not overwritten. The audit uses the Python standard library, accepts up to 250000 rows, reports missing/nonfinite values, all-zero and constant fields, clock duplicates, backward steps, median interval, long gaps, circular yaw statistics and wrapped aircraft/gimbal yaw differences. GPS coordinate pairs are checked for plausible ranges and nonzero pair only; no coordinates or absolute timestamps are exported. Numeric fields remain decoder values with unverified units and reference frames. No live feed integration, map or observed object geolocation.

The wall-clock audit accepts ISO timestamps with explicit timezone only. A missing or naive wall clock is not silently converted. The median cadence is computed only for positive adjacent intervals; backwards and duplicate intervals are separate. Constant values are not automatically treated as bad measurements. Verify source conventions and sensor behavior independently.

Eight tests use synthetic fixtures. No real log data included in the repository. Keep raw and decoded logs within the ignored recordings directory. No new dependencies.
