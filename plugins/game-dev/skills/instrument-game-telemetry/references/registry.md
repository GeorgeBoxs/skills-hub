## The format

JSON in a `.ugtr` file at `Assets/Resources/Telemetry/telemetry_registry.ugtr`, in version control, reviewed
like code. It sits under `Resources/` on purpose: the player build carries it, and the runtime
flags anything the manifest does not declare . Anyone unpacking the build can read
the inventory, so it holds nouns and notes, never secrets. No other path works: a manifest
anywhere else is not packed, and the build warns about it.
It follows the registry manifest schema `1.0-draft`. Required top-level
fields: `$schema`, `schema_version`, `project`, `profile`. The version of the registry is the
version segment of `$schema` — e.g. `v1` from
`https://ugs-config-schemas.unity3d.com/v1/insights/telemetry-registry.schema.json`.
Every other section is present when the game has the concept and may be omitted when it does not.
The first line is always the `$schema` reference, so editors check the file against the format
as it is written. The JSON Schema itself does not require `$schema` (backend services strip it
before storing a manifest), so `telemetry_validate_registry` will not report it missing: always
write it anyway, and add it to any manifest that lacks it.

```json
{
  "$schema": "https://ugs-config-schemas.unity3d.com/v1/insights/telemetry-registry.schema.json",
  "schema_version": "1.0-draft",
  "project": {
    "unity_project_id": "<cloud project id, or the product name when not cloud-linked>",
    "app_version": "<PlayerSettings.bundleVersion>",
    "audience": "general | children | mixed",
    "identity": { "source": "ugs_authentication | game_center | google_play_games | developer", "note": "" }
  },
  "profile": {
    "progression_topology": "linear_levels | saga_map | chapter_episodic | run_based | prestige_loop | seasonal_ladder | rank_ladder | collection_catalog | open_sandbox | flat_none",
    "session_cadence": "bite_size | match_rounds | long_form",
    "appointment_pressure": false,
    "economy_structure": ["none | entitlement_only | single_soft | dual_hard_soft | energy_gated | gacha_pity | marketplace"],
    "monetization": ["none | ad_supported | premium_unlock | consumable_iap | gacha | battle_pass | subscription"],
    "social_fabric": "solo | async_competitive | sync_pvp | cooperative",
    "content_model": { "authorship": "authored | procedural | ugc", "delivery": "static | ota | live_ops" },
    "skill_expression": "puzzle | execution_twitch | strategic | collection_patience | knowledge_recall",
    "player_role": "symmetric | creator_consumer",
    "consent_surfaces": ["cmp | att | coppa_gate | in_app | none"],
    "declared_by": "agent",
    "confidence_notes": "which axes were ambiguous and what evidence decided them"
  },
  "screens": [ { "id": "scr_title", "name": "Title", "kind": "menu | hud | overlay | gameplay | system",
                 "unity_ref": { "scene": "", "class": "", "object_path": "" }, "nav_edges": ["scr_shop"] } ],
  "modes": [ { "id": "mode_endless", "name": "Endless" } ],
  "progression": { "structure": "linear | graph | endless | seasonal | catalog",
                   "nodes": [ { "id": "node_w1_l1", "name": "1-1", "ordinal": 1, "difficulty": "", "objectives_total": 3 } ] },
  "phases": [ { "id": "phase_boss_enraged", "name": "Boss: Enraged", "kind": "boss | round | checkpoint | tier | state" } ],
  "resources": [ { "id": "res_coins", "name": "Coins", "kind": "soft_currency | hard_currency | energy | material | ticket | xp | other",
                   "sources": ["run_pickup"], "sinks": ["shop_upgrade"] } ],
  "products": [ { "id": "prod_coins_small", "store_product_id": "com.game.coins.small", "kind": "consumable | non_consumable | subscription",
                  "grants": [ { "resource": "res_coins", "amount": 500 } ] } ],
  "ad_placements": [ { "id": "adp_revive", "format": "rewarded | interstitial | banner | app_open | audio", "moment": "revive_offer" } ],
  "flows": [ { "id": "flow_ftue", "kind": "ftue | tutorial | checkout | consent | custom",
               "steps": [ { "id": "fstep_move", "name": "Move" } ] } ],
  "enums": { "outcome_reasons": [], "difficulty_labels": [], "earn_spend_reasons": [] },
  "entitlements": [ { "id": "ent_no_ads", "unlock_rule": "bundled | free | iap | rewarded_ad | easter_egg | subscription" } ],
  "quests": [ { "id": "qst_daily_runs", "name": "Daily Runs", "quest_line": "", "objective": {}, "cycle": {} } ],
  "custom_events": [ { "name": "x_near_miss",
                       "version": "0.1.0",
                       "trigger_note": "player clears a hazard within the near-miss threshold, mid-attempt",
                       "owner_note": "none — no standard event covers near misses" } ],
  "dynamic": { "enabled": false, "entity_types": ["progression.nodes | screens | liveops_events | ugc_content"] }
}
```

`phases` is an Insights addition, not yet in the spec format: `EnterPhase` takes a registry
reference, and the spec defines no phase entity to resolve it against. Declare one entry per
distinct phase the game enters — boss phases, rounds, checkpoint segments, difficulty tiers,
or a bounded standing state whose duration is the signal — with a `kind` naming which.

Native-resident screens additionally carry `residence: native_shell` ; a progression node, resource, or product may carry declared attribute
keys the dynamic channel will fill.

Normative rules:

- **Typed id prefixes**, lowercase snake_case after the prefix: `scr_ / mode_ / node_ /
  phase_ / res_ / prod_ / adp_ / flow_ / fstep_ / ent_ / qst_`. Custom events are `x_`-prefixed. The
  same id is what the code passes — `EnterScreen("scr_title")`, never `"Title"` or a scene
  name.
- **Ids are immutable.** A rename changes `name`, never `id`. Evolution is additive; a
  removal is a tombstone, `"retired": true`, never a deletion.
- **One id per concept.** A surface reached from two places is one screen with two nav
  edges, not two screens.
- **The profile is authored, never inferred at runtime.** `audience` and `identity` are
  declarations the runtime stamps, not facts the client discovers.
