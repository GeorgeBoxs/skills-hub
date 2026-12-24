## Trigger classes

- **T1 — automatic.** The session context is the runtime's job once you call
  `EnterSession`/`ExitSession`. Verify it emits; never duplicate lifecycle moments with
  custom events (`app_open`-style names are derived downstream, never sent).
- **T2 — declared.** Screens, from the survey's classification as declared in the registry
  manifest.
- **T3 — owned surfaces.** Purchases from the IAP integration callbacks; the ad funnel from
  the mediation SDK callbacks; economy from the wallet chokepoint.
- **T4 — placed calls.** Everything else: contexts on state transitions, point events at
  their moments, ideally from one bus subscriber.

## Contexts

Contexts go on state transitions. Never in UI button handlers, never in scene `Start()`,
never in ad callbacks — the three classic mistakes. `EnterAttempt` fires where the player
gains control; `ExitAttempt` fires at every terminal path (win, fail, quit, teardown).

## Screens

`EnterScreen` / `ExitScreen` where the screen is actually shown and hidden. Ids are the
registry manifest's `scr_` ids, never raw scene names, and never auto-tracked from
`SceneManager.sceneLoaded`. Use `navDirection` if the game distinguishes drill-in from back.
Dialogs and popups that appear over a screen (pause, game over, level up) are always overlay
screens (`overlay: true`) — instrument each from the survey or deliberately exclude it; never
mix flat and overlay for the same kind of UI.

## Outcomes

Pick the `Outcome` where the reason is known, never inside a shared close path that always
reports `Completed`. Map consistently: won → `Completed`, lost/died → `Failed`, backed out
mid-run → `Abandoned`, app quit → `Quit`.

**Attempt exits carry `outcomeReason`, and its vocabulary is declared, not improvised:**

- A **Failed** exit always carries the cause (`fall`, `hazard`, `timeout`, ...): the fail
  curve is computed from it, and a failed exit without a reason is a verify finding. Declare
  the values in the registry's `enums.outcome_reasons`; a reason outside the declared enum
  is also a finding.
- On a **run-based** topology, `Completed` IS the natural terminal (death, final wave,
  timer), so the completion carries the cause the same way; objective-declared completions
  omit it.
- A **Skipped** exit's reason is the skip rail, spec-fixed: `rewarded_ad | currency | free`.
- The **`sys_*` namespace is the runtime's**, never yours to write: the runtime's own
  structural exits stamp reasons such as `sys_quit`, `sys_parent_exited`, and
  `sys_reconciled` (the frame-checkpoint reconciliation). Game code never emits a `sys_`
  reason, and the registry never declares one.
- Teardown paths use plain outcomes with the reason where one is known: app quit →
  `Quit`, pause-to-title backing out of a run → `Abandoned`.

## Teardown

On every target but WebGL the package handles the quit itself: its `Application.quitting`
handler, registered at `Apply()`, exits every open frame deepest first (the session
`Completed` / `sys_quit`, the frames inside it `Quit` / `sys_parent_exited`), and a kill is
reconciled on the next launch from the frame checkpoint (Known runtime limitation, below).
Do not add a handler of your own there: a second one exits an empty stack and warns. The
checkpoint is off on WebGL and the package registers no quit handler there, so keep a manual
handler under `#if UNITY_WEBGL && !UNITY_EDITOR` (the Editor with WebGL as the active target
still runs the package's handler): in the quit path (`Application.quitting`), exit every
still-open context innermost-first, ending with `ExitSession`, the quit's attempt exit using
`Outcome.Quit`; the handler never fabricates a reason it does not know, and any
runtime-injected reason rides the `sys_*` namespace per the Outcomes rule above. Current
engines build no Insights module for WebGL, so nothing is delivered there; the handler is
forward compatibility, and the report says so.
