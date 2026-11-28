# MK-III — Environmental observations

The optional Operations Console panel summarizes anonymous, frame-level environmental candidates: road vehicles, infrastructure and possible fire/smoke/debris/fallen trees/flooded road. Open it using **MK-III Observations** next to the view selector. Existing inference, RTMP acquisition and recognition laboratories are unchanged. No extra packages or models.

Use Combined traffic + hazards for the broadest configured vocabulary. The panel only reports the currently displayed fresh annotated frame, and pauses for frozen, raw, disconnected or stale views. Coverage is derived from per-frame model timing metadata and selected profile. "Not evaluated" is distinct from zero; World-only classes are unavailable when World did not execute. Zero candidates does not establish safety. Counts are candidate boxes rather than unique vehicles, traffic density, verified hazards, or counts per unit area. Different labels may overlap. No tracking, location inference, recording, identity analysis, automatic enforcement, or persistent history is added. There are no automatic incident alerts or claims of operational accuracy.

Run from the existing environment:

```cmd
.venv\Scripts\python.exe -m unittest discover -v
"Run Integrated Flight Monitor.bat"
```

Nine additional unit tests exercise coverage, source attribution, empty detections, invalid boxes, and view state. They do not verify Tk rendering or field detection accuracy. Validate the panel on controlled scenes before relying on it. The next spatial milestone should be a calibrated synthetic ground-plane mapping demonstration; live telemetry availability and projection accuracy remain unresolved.
