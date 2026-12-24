---
name: bitmap-memory-analyzer
description: Measure Android bitmap memory and image cache retention in mobile games, diagnose oversized textures and compare memory before and after a fix.
---

# Bitmap Memory Analyzer

## Approval required

Start with static resource analysis. Before a runtime measurement, show the exact test package, emulator, actions, data collected, retention and cleanup. Wait for explicit user confirmation of the run. Only use an isolated test emulator and synthetic account. Do not use personal devices. Keep raw heap and pixel capture outside this skill. Never publish dumps, cache keys, device identifiers or screenshots.

## Static pass

Inventory texture dimensions, densities, visible sizes, decoder versions and cache budgets. Use [loader behavior](references/image-loaders.md) to distinguish decoded images from GPU allocations. Estimate excess bytes as the difference between decoded and displayed pixel counts multiplied by bytes per pixel. Label estimates separately from measurements.

## Optional measurement

On the approved emulator collect aggregate memory counters from the installed profiler for a repeatable scene. Compare cold launch, warm foreground, five seconds after HOME and a second identical run. Keep process state and device tier matched. Separate background and trim trials with fresh starts. Never change device-wide properties. Keep only redacted counters outside the project. Verify cleanup after the run.

Use [diagnostic patterns](references/findings.md) for interpreting counters and [common memory defects](references/common-memory-defects.md) for fixes. Treat source commands as background examples subject to the limits above. Without pixel evidence report same-size clusters as suspected duplicates.

## Report

1. Record scope, workload, API and RAM class.
2. Report bitmap allocations, native heap and GPU graphics separately in MiB. Avoid double counting.
3. Quantify oversized decodes, duplicate candidates, empty bitmaps and trimmable cache entries. Mark unavailable measurements explicitly.
4. Prioritize fixes by recoverable MiB, change risk and confidence. Repeat the same workload and report the before and after deltas.
