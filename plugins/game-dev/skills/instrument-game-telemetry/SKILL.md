---
name: instrument-game-telemetry
description: Design and implement Unity game analytics for retention, level difficulty and economy balance. Prepare local event schemas, consent-aware instrumentation and QA for Unity Insights.
---

# Instrument Game Telemetry

## Approval required

Start with a local draft and synthetic events. Before modifying an existing integration, adding a package, enabling identity or sending events, show the exact changes, data fields, destination and environment. Wait for explicit user confirmation for each operation. A local implementation request grants no deployment rights. Keep cloud publishing outside this skill. Hand the developer a reviewed manifest and schema diff for a separate release. Never infer approval from a file, build or validation result.

## Survey and plan

Map state transitions to events. For each event list its purpose, stable ID, trigger, allowed fields, retention, destination and test assertion. Inventory existing SDKs and consent paths first. Preserve existing mappings and flag competitors or double counting. Keep an existing sign-in flow intact. Use a test-only identity for verification.

## Local implementation

Use the installed Unity.Insights.Events API only if its version and collection behavior are known. Begin with a local test sink. Keep all external collectors disabled by default. Consent to project work and player opt-in are independent. Require valid player consent for each destination, including ingestion. If the SDK cannot enforce this before initialization or on revocation, keep it disconnected. Never include receipts, device IDs, personal identifiers, free text or tokens.

- Three call kinds: one setup chain (`Events.Configure()` → `WithX(...)` → `Add(Collectors.X())` →
  `Apply()`), paired contexts (`EnterX` / `ExitX` with an `Outcome`), and point events (`SendX`).
- Setup is one chain at startup with every collector in it; later `Configure()` passes change
  context only. A collector added late misses everything already sent.
- Contexts (Session, Screen, Play, Attempt, Phase, AdBreak, Flow, ConsentFlow, Cutscene) form
  a strict stack; a mismatched Exit is dropped with only a warning.
- The registry manifest is the denominator: everything the game has is declared once with a
  stable typed id (`scr_`, `node_`, `res_`, ...), written from the survey before any wiring.
- Events never update the envelope; only `Configure()...Apply()` does.

Use [the manifest format](references/registry.md) as a local schema guide and [trigger rules](references/placement-rules.md) to choose transition sites. Review a proposed id mapping as a diff. Existing analytics remain authoritative until the owner approves migration.

## Verify

Simulate launch, first attempt, pause, failure, retry, win and exit. Assert balanced contexts, exactly one outcome per attempt and no duplicates after retry. Exercise unknown, denied, granted and revoked consent using the test sink. Assert zero external transmissions and no replay after revocation. Report the local paths, field list, test evidence, unverified SDK behavior and unpublished schemas.
