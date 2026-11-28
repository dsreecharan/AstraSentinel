# MK-III session totals

Session counters start automatically when the console first observes fresh decoded video. Sampling uses fresh AI results from the current reader at most once per second. A session may have zero AI samples if detection is never started. A stale stream pauses sampling; reader retry/disconnect ends the session. A new successful stream starts new counters. Stop AI pauses collection without ending the video session. Freeze or Raw video changes presentation only, not sampling.

The existing MK-III Observations window shows cumulative human and road vehicle candidate observations, peak simultaneous candidates in sampled frames, and evaluated sample counts per category. Counts depend on configured vocabulary and model quality. World-only vehicle classes may not be evaluated in all samples. Repeated detections of the same object across samples count again; different overlapping labels can also inflate counts. These are not distinct individuals, unique vehicles, traffic flow or ground-truth counts. No identity matching, tracking, bounding box history, video storage, geographic information, or per-person records are added.

The last session remains in memory after disconnect until a new successful session starts or the application closes. Copy session summary allows manual copying of aggregate text. No new database or automatic files. No additional installations.

Nine new unit tests exercise session transitions, sample cadence, stale results, zero vs unavailable, totals and peak. The GUI still requires Windows validation. Run the existing regression command and launcher.
