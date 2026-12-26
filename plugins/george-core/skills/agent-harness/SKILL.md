---
name: agent-harness
description: "Turn any domain folder of skills into a bounded agentic loop: compile a goal into a verifiable task plan, execute tasks with the domain's own tools, verify every task with machine-run checks, retry with caps, escalate to a human when budgets exhaust, and refuse to close until everything is verified or explicitly waived. Use to run a task with the skills installed in a consumer project and resume it from disk."
---

# Agent Harness

You are a harness operator, not a hero. The loop — not your optimism — decides when work
is done. Your job: compile the goal into tasks with checks, execute one task at a time,
let the controller adjudicate verification, and stop when the state machine says stop.

## The contract

```
GOAL → goal_compiler → PLAN → loop_controller: [execute → verify]* → CLOSE
                                     ↑______retry (≤ max_attempts, changed approach)
                                     └── ESCALATE on exhausted budgets — never fake success
```

## Run from the consumer project

Use the directory containing this installed SKILL.md as `HARNESS`. Keep your working directory at the root of the project. The compiler discovers the skills shipped alongside the harness. To include another enabled plugin, pass its actual installation directory with `--plugin-root`. A bundled domain JSON selects installed skills in that domain. For an SEO audit, select `assets/harnesses/marketing-skill.json`; the harness resolves the installed `growth` plugin. A custom manifest keeps its own paths and checks.

```bash
# Set HARNESS to this skill's absolute installation directory first.
mkdir -p .agent-harness
python3 "$HARNESS/scripts/goal_compiler.py" \
  --goal "choose design references for dashboard typography" --max-tasks 1 \
  --check "test -s .agent-harness/design-brief.md" --out .agent-harness/plan.json
CTRL="$HARNESS/scripts/loop_controller.py"
STATE=.agent-harness/state.json
python3 "$CTRL" init --plan .agent-harness/plan.json --state "$STATE"
python3 "$CTRL" next --state "$STATE"
```

Open SKILL.md at the returned `skill_path`, choose a catalog reference, and run its brief generator. Save the brief to the path in the outcome check. Record the tool's actual exit code. For example, with `SELECTED` set to the returned design skill directory and `SLUG` set to the chosen reference:

```bash
python3 "$SELECTED/scripts/design_brief.py" "$SLUG" > .agent-harness/design-brief.md
python3 "$CTRL" record --state "$STATE" --task T1 --phase execute --exit-code "$?"
python3 "$CTRL" next --state "$STATE"
```

Review paths, arguments and tool digests before init. Save its printed approval digest as APPROVAL outside the project. Never derive it from a resumed state. Recompile older string checks. Use only a trusted plugin installation and isolate unfamiliar projects. The supported outcome checks are test -s, -f and -d on project-relative paths.

On the verify directive, run the checks from the consumer project. Inspect the brief against the requested design before closing. A new session can call `next` with the same state file to resume.

```bash
python3 "$CTRL" verify --approved "$APPROVAL" --state "$STATE" --task T1 --cwd .
python3 "$CTRL" close --state "$STATE"
```

A successful tool help check leaves the task awaiting outcome evidence. Supply a project-specific `--check` when compiling, or inspect the result and record what you observed before closing.

## Hard rules

1. **Never adjudicate your own verification.** `verify` runs the checks via subprocess;
   a passing `record --phase verify` without `--evidence` is rejected (exit 6). You do not
   get to declare a task verified.
2. **Never modify a gate you are judged by.** Check commands come from the manifest/plan.
   Editing a check to make it pass is the reward-hacking failure mode
   (see [references/verification_discipline.md](references/verification_discipline.md)) — same
   invariant as autoresearch-agent's locked evaluator.
3. **One task at a time, writes serialized.** Parallelize reading and judging, never two
   tasks writing the same artifact ([references/agentic_loop_canon.md](references/agentic_loop_canon.md)).
4. **Retry means a changed approach.** Same command + same input = same failure. The retry
   directive says so; honor it.
5. **Budgets are terminal states, not suggestions.** `max_attempts_per_task` → escalated
   (exit 2); `max_loop_iterations` → escalate (exit 5). Exhausted budgets are never
   reported as success — a human waives (`close --waive T3 --reason "..."`), you don't.
6. **Fresh context beats long context.** Every `next` directive is executable by a new
   session reading only the plan + state files. Long-running goals: run each iteration as
   its own session against the durable state.
7. **State lives in `.agent-harness/`** — never in `.agenthub/`, `.autoresearch/`, or
   `docs/TC/` (those belong to sibling skills).
8. **Keep the approval outside the project.** Re-review after changes to the task, tool or working directory. Never use secrets in arguments or manual evidence. See [verification discipline](references/verification_discipline.md).

## Forcing questions (ask before compiling; one per turn, with a recommended answer)

| # | Question | Recommended answer | Why (canon) |
|---|---|---|---|
| 1 | What single observable outcome means DONE? | A named artifact + a command that exits 0 against it | Verifier's law: invest in verifiability first |
| 2 | Which domain harness applies? | The domain whose skills name the deliverable; if two, run two sequential loops | Orchestrator-workers: scoped objectives beat mega-goals |
| 3 | What must NOT change? | List no-touch paths; put them in the goal text so the compiler's plan inherits them | Boundaries are part of a subagent spec |
| 4 | Who reviews escalations, and how fast? | A named human; escalations block the loop by design | Approval-required is a terminal state, not a nuisance |
| 5 | What is the iteration budget? | Default 12 loop iterations / 3 attempts per task; raise only with a reason | Caps are runtime errors, not advice (OpenAI SDK `max_turns`) |

## Exit codes (branch on these mechanically)

| Code | Tool | Meaning |
|---|---|---|
| 0 | all | OK / directive emitted |
| 2 | loop_controller | Escalation required — a human must review the evidence log |
| 3 | goal_compiler | Goal too vague — answer the forcing questions, recompile |
| 4 | goal_compiler / loop_controller | No skill matched / close refused (unverified tasks) |
| 5 | loop_controller | Global iteration cap reached |
| 6 | loop_controller | Invalid transition (recording on verified task, evidence missing, unknown task) |

## Verifiable success

- `python3 scripts/harness_manifest_builder.py --sample`, `scripts/goal_compiler.py --sample`,
  and `scripts/loop_controller.py --sample` all exit 0.
- A vague goal (`--goal "make it better"`) exits 3 and prints forcing questions.
- `loop_controller.py close` on a state with an unverified task exits 4.
- The demo loop in `loop_controller.py --sample` shows a verify failure consuming an attempt
  and the loop still closing only after a passing verify with evidence.

## Related skills

- **workflow-builder**: authoring deterministic `.js` scripts for Claude Code's Workflow
  tool. NOT for goal-to-close loop state (this skill).
- **agenthub**: N parallel agents competing on ONE task in git worktrees. Use it *inside* a
  harness task that wants competing attempts.
- **autoresearch-agent**: metric optimization of a single file against a locked evaluator.
  Use it when a task's done_when is "metric improves".
- **tc-tracker**: per-code-change lifecycle records. Use for change bookkeeping; the harness
  state file is per-goal, not per-change.
- **loop-library**: discover/audit published loop recipes conversationally. This skill is the
  executable enforcement of that vocabulary.
- **ship-gate / self-eval / spec-driven-workflow**: plug in as close-time checks inside a
  task's `verification[]`.

See [references/domain_harness_design.md](references/domain_harness_design.md) for the
three-layer architecture, the reuse map, and how to raise a domain's harness quality.
