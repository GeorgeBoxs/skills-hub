# skills-hub

Personal hub of Claude Code and Codex skills: **the single marketplace that all my projects use**. It holds my own skills plus curated copies from upstream repositories. A merge to `main` is a release for every project (installed plugins follow it when updates are enabled).

## Layout

```
.claude-plugin/marketplace.json   # marketplace manifest (12 plugins, 143 skills)
plugins/
  george-core/   # own skills (6)
  design/        # design and UX (7)
  game-dev/      # mobile games, game design, 2D/3D assets, engines and release (24)
  landing-cro/   # landing pages and conversion (7)
  product/       # product (9)
  growth/        # growth and marketing (16)
  security/      # cybersecurity (10)
  engineering/   # engineering (17)
  business/      # sales, revops, customer success (4)
  c-level/       # virtual C-suite and strategy (32)
  finance/       # finance and SaaS metrics (3)
  pm/            # project management (8)
sources.lock                      # where the vendored upstream skills come from, pinned to a SHA
scripts/sync_upstream.py          # refreshes the vendored copies per sources.lock
.github/workflows/sync-upstream.yml  # weekly sync → PR for review
```

## Using it in a project

In the project's `.claude/settings.json` (the project template already includes this):

```json
{
  "extraKnownMarketplaces": {
    "skills-hub": {
      "source": { "source": "github", "repo": "GeorgeBoxs/skills-hub" },
      "autoUpdate": true
    }
  },
  "enabledPlugins": {
    "george-core@skills-hub": true,
    "design@skills-hub": true,
    "landing-cro@skills-hub": true,
    "product@skills-hub": true,
    "growth@skills-hub": true,
    "engineering@skills-hub": true,
    "security@skills-hub": true
  }
}
```

Then, once per project: `/plugin install george-core@skills-hub` (and the other bundles). Skills are available as `george-core:ship-gate`, `engineering:database-designer`, and so on. The repo is private — consuming it works through your local git/gh access.

The business plugins (`business`, `c-level`, `finance`, `pm`) are intentionally left out of the
template's default `enabledPlugins` — install them as needed:
`/plugin install c-level@skills-hub`.

### Mobile game projects

Install `game-dev@skills-hub` for a game project. Use `/plugin install game-dev@skills-hub` in Claude Code or `codex plugin add game-dev@skills-hub` in Codex. Enable `growth@skills-hub` for store listings, trailers and acquisition.

| Work | Skills |
| --- | --- |
| Turn a pitch into a playable loop, then plan the first playtest | `gameplay-mechanism-designer`, `game-design-reality-check`, `game-design`, `level-design` |
| Build a touch-first game on iOS or Android | `mobile-games`, `unity-development`, `godot-development`, `game-ui-design` |
| Prototype 2D and 3D games, plan art and animation, and design audio | `2d-games`, `3d-games`, `game-art`, `shader-programming`, `animation-systems`, `game-audio`, `game-universe-studio` |
| Design the in-game economy, check a store submission and monitor rollout | `game-monetization`, `mobile-release` |
| Measure frame time and replay browser controls | `performance-optimization`, `web-game-playtest` |
| Plan Unity analytics and manage atlas imports | `instrument-game-telemetry`, `manage-sprite-atlas` |
| Inspect local Android traces and image memory | `android-profiler`, `bitmap-memory-analyzer` |
| Prepare and check assets with local PNG helpers | `create-game-assets` |
| Improve the store listing, storyboard trailers and test acquisition campaigns | `growth:app-store-optimization`, `growth:cinematic-shot-prompting`, `growth:ad-creative`, `growth:marketing-demand-acquisition` |

Run `python3 scripts/sync_upstream.py --discover game-dev` to search the current skill sources for unmapped candidates. Weekly sync PRs highlight new matches with **[game-dev]**. Add the mappings you want to `sources.lock` to start syncing those skills.

## How updates flow

- **Upstream → hub**: the `sync-upstream` workflow (Mondays 06:00 UTC, or manually via *Run workflow*) clones the upstreams from `sources.lock`, replaces the vendored copies, bumps the SHA and opens a PR. Reviewed imports also require renewed approval when the upstream tree changes. `SYNC_NOTES.md` (also used as the PR description) shows warnings (e.g. a skill removed upstream) and new upstream skills with their descriptions.
- **New upstream skills** are not picked up automatically: the sync only refreshes what is mapped in `sources.lock`. To take a candidate from `SYNC_NOTES.md`, add its mapping to `sources.lock` and re-run `scripts/sync_upstream.py`.
- **Design references**: the same workflow refreshes the awesome-design-md catalog; full DESIGN.md files are read on demand.
- **Hub → projects**: Enable auto-update for `skills-hub` in Claude Code’s plugin manager. Installed plugins then follow reviewed commits on `main`; reload plugins or start a new session after updating. Codex uses its own marketplace and cache: refresh with `codex plugin marketplace upgrade skills-hub` and install/update the desired plugins with `codex plugin add <name>@skills-hub`.

## Rules

- **Don't edit** vendored skills — currently every plugin except `george-core` (the exact list is the `to` fields in `sources.lock`); the sync overwrites them. Need a change → either remove the mapping from `sources.lock` (the skill becomes your own) or contribute upstream.
- Own skills go in `plugins/george-core/skills/<name>/SKILL.md` (or a new plugin + an entry in `marketplace.json`).
- A new upstream source = a new entry in `sources.lock` (repo, branch, sha, mappings).
- Repo-specific skills (such as `repo-conventions`) do **not** belong here — they live in their own project's `.claude/skills/`.

## Engineering integrations

Engineering includes paired regression evals, local transcript verification, Superpowers' verification-before-completion and Addy Osmani's source-driven-development. The sync PR reports five deterministic consumer checks. Run them locally with `python3 scripts/consumer_pilot.py`. Use `--baseline <hub-checkout>` for comparison and `--template <startup-template-checkout>` to exercise a clean clone of the actual consumer.

Upstream licenses and attribution are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Exact revisions and mappings are in [sources.lock](sources.lock).

CI scans each added or modified skill directory with [NVIDIA SkillSpector](https://github.com/NVIDIA/SkillSpector) v2.13.8 before the consumer pilot. Static scanning runs without an LLM or API keys. A scanner failure, incomplete coverage or a `DO_NOT_INSTALL` recommendation fails verification. An automatic import with `CAUTION` requires a recorded review. The Actions summary names each skill and the corresponding JSON report in the seven-day artifact. Weekly syncs can still open a review PR with a failed status so the owner can inspect the findings.

CI can apply an exact NVIDIA finding fingerprint only to a reviewed bundle. For example, the [game UI review](scripts/security-reviews/game-dev/game-ui-design/) records four findings about button labels, exit confirmation and reduced motion. Each baseline has a SHA-256 digest in its review record. Glob rules are forbidden. A changed file, added file, executable, symlink or modified baseline invalidates approval. A stale fingerprint count fails the scan. The JSON reports retain the reviewed findings. Keep these records under independent code review because a contributor able to edit both code and records can propose a new approval.

### Changes for existing consumers

- Recompile old harness plans. Inspect the paths, tool hashes and structured arguments. Keep the digest printed by `init` outside the project and supply it with `verify --approved "$APPROVAL"`. Supported outcomes are project-relative `test -s`, `-f` and `-d` checks. Help and samples require separate evidence. Use an isolated worker for untrusted code.
- The worktree helpers take CLI options and can produce JSON. Environment transfer requires an explicit `--copy-env` filename. It cannot run alongside dependency installation. Cleanup leaves dirty or ignored files intact.
- Pass `--strict` to the environment auditor in CI. The skill auditor reads a local checkout only. Keep third-party instructions and scan results private.
- Preview the SaaS scaffold before using `--apply`. Choose a fresh directory. The SEO checker uses local input by default. A direct, public HTTPS fetch needs `--allow-network` and rejects redirects.
- The landing skill defaults to embedded assets. Analytics tags require opt-in. Reports omit raw secrets, prompts and incident messages. Keep source evidence separately in an authorized workspace.

## Release categories

| Category | CI admission | Use in a project |
| --- | --- | --- |
| `auto` | Complete, successful static scan with SAFE | Ordinary project permissions |
| `manual` | Reviewed file list and SHA-256 hashes, complete SAFE or CAUTION | Only the reviewed bundle is eligible |
| `confirm` | All manual checks plus a reviewed approval section | The agent must present the operation and wait for explicit user confirmation before the listed sensitive action |

These checks cover changed skills and all outstanding review invalidations. They do not merge pull requests. The confirmation step is an agent instruction. External account permissions and device isolation remain the responsibility of the runtime. The telemetry adaptation only prepares local changes. Cloud publishing, automatic Perfetto installation, raw bitmap dumps and bulk atlas scripts are excluded.

The browser runner requires an absolute `HUB_PLAYWRIGHT_ROOT` pointing to an isolated tools directory containing a locked Playwright installation under `node_modules`. Use a trusted build and static loopback server. The helper blocks off-origin requests and redirects. For untrusted games use OS-level network isolation. PNG checks accept flat 8-bit RGB and RGBA up to 4 megapixels without an external decoder.

### Reviewing an upstream update

1. Inspect the changed upstream skill tree and any new files. A changed or missing tree in `reviewed_imports` sets `pending` in `sources.lock`. Weekly sync keeps the approved files and reports the pending tree. CI blocks release even when the skill itself has no diff.
2. In a separate checkout at the pinned revision, stage only the relative paths in `include`, with mode 0644. Apply the reviewed `changes.patch` using Git and reconcile upstream edits. Keep the patch relative to the skill root. Review the full result, then update the tree ID and remove `pending`. Never edit a deployed copy by hand.
3. Record the decision and rationale under `scripts/security-reviews/<plugin>/<skill>/`. Use `skill_policy.files` on the reviewed staging directory for `files.json` and `skill_policy.import_digest` on the approved mapping and patch for `import_sha256`. Ordinary manual reviews only need the file manifest and decision. The scheduled job never refreshes approvals.
4. Regenerate through sync. Run `python3 scripts/sync_upstream.py --verify-reviewed` to reproduce the protected imports at their exact commits without changing the workspace. Stage the reviewed diff and run the scanner before executing any new helpers. Then run `python3 -B -m unittest discover -s scripts` and the consumer pilot.
