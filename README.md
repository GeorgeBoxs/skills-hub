# skills-hub

Personal hub of Claude Code and Codex skills: **the single marketplace that all my projects use**. It holds my own skills plus curated copies from upstream repositories. A merge to `main` is a release for every project (installed plugins follow it when updates are enabled).

## Layout

```
.claude-plugin/marketplace.json   # marketplace manifest (11 plugins, 116 skills)
plugins/
  george-core/   # own skills (6)
  design/        # design and UX (7)
  landing-cro/   # landing pages and conversion (7)
  product/       # product (9)
  growth/        # growth and marketing (13)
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

## How updates flow

- **Upstream → hub**: the `sync-upstream` workflow (Mondays 06:00 UTC, or manually via *Run workflow*) clones the upstreams from `sources.lock`, replaces the vendored copies, bumps the SHA and opens a PR. Reviewing the diff is the only manual step. `SYNC_NOTES.md` (also used as the PR description) shows warnings (e.g. a skill removed upstream) and new upstream skills with their descriptions.
- **New upstream skills** are not picked up automatically: the sync only refreshes what is mapped in `sources.lock`. To take a candidate from `SYNC_NOTES.md`, add its mapping to `sources.lock` and re-run `scripts/sync_upstream.py`.
- **Design references**: the same workflow refreshes the awesome-design-md catalog; full DESIGN.md files are read on demand.
- **Hub → projects**: Enable auto-update for `skills-hub` in Claude Code’s plugin manager. Installed plugins then follow reviewed commits on `main`; reload plugins or start a new session after updating. Codex uses its own marketplace and cache: refresh with `codex plugin marketplace upgrade skills-hub` and install/update the desired plugins with `codex plugin add <name>@skills-hub`.

## Rules

- **Don't edit** vendored skills — currently every plugin except `george-core` (the exact list is the `to` fields in `sources.lock`); the sync overwrites them. Need a change → either remove the mapping from `sources.lock` (the skill becomes your own) or contribute upstream.
- Own skills go in `plugins/george-core/skills/<name>/SKILL.md` (or a new plugin + an entry in `marketplace.json`).
- A new upstream source = a new entry in `sources.lock` (repo, branch, sha, mappings).
- Repo-specific skills (such as `repo-conventions`) do **not** belong here — they live in their own project's `.claude/skills/`.

## Engineering integrations

Engineering includes paired regression evals, local transcript verification, Superpowers' verification-before-completion and Addy Osmani's source-driven-development. The sync PR reports three deterministic consumer checks. Run them locally with `python3 scripts/consumer_pilot.py`. Use `--baseline <hub-checkout>` for comparison and `--template <startup-template-checkout>` to exercise a clean clone of the actual consumer.

Upstream licenses and attribution are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Exact revisions and mappings are in [sources.lock](sources.lock).

CI scans each added or modified skill directory with [NVIDIA SkillSpector](https://github.com/NVIDIA/SkillSpector) v2.13.8 before the consumer pilot. Static scanning runs without an LLM or API keys. A scanner failure, incomplete coverage or a `DO_NOT_INSTALL` recommendation fails verification. `CAUTION` remains visible for human review. The Actions summary names each skill and the corresponding JSON report in the seven-day artifact. Weekly syncs can still open a review PR with a failed status so the owner can inspect the findings.
