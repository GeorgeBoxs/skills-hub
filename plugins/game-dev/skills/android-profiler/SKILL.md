---
name: android-profiler
description: Diagnose mobile game jank, GPU and CPU stalls, startup and memory bottlenecks from local Android Perfetto traces or design a test capture.
---

# Android Profiler

## Approval required

Default to offline query design. Before inspecting a trace or starting a device recording, state the test device, app, duration, fields, local storage and cleanup plan. Wait for explicit user confirmation. Only use synthetic accounts and a test device. Keep traces in a private temporary directory outside repositories. Report aggregated timings only. Do not fetch or share recordings.

## Local analysis

Use a previously provisioned trace processor whose absolute path and digest match the trusted tool manifest for this environment. Verify the executable again before each session. If the tool is missing, unverified or a downloader wrapper, stop at the query plan. Never install a binary, alter PATH or trust a cached download. Only accept local files from the agreed test run.

For a new capture, isolate one reproducible interaction. Use the existing Android Studio system trace recorder on the approved test target. Select scheduling, graphics and frame timeline data, record a bounded interval with a warm-up, then stop. Avoid heap contents and screenshots. Remove only this run's temporary data according to the agreed plan.

Use [PerfettoSQL guidance](references/perfetto/sql.md) to inspect frame deadlines, process and thread lifetimes, scheduler state and blocking intervals. Compare a matched baseline with the same device, level and power mode. Use the [diagnostic checklist](workflows/system-trace-analysis/system-trace-analysis.md) for root cause analysis. Return the slow interval, evidence, uncertainty and one retest.
