---
name: manage-sprite-atlas
description: Plan, build and verify Unity SpriteAtlas V2 master and variant atlases, packing, mobile texture settings and delivery groups.
---

# Manage Sprite Atlas

## Approval required

Start with a read-only inventory. Before writing any assets, changing import settings or running Editor code, list source sprites, exact output paths, affected files and expected diff. Wait for explicit user confirmation of that list. Stop on scope changes. Use version control or a verified backup. Keep the current build pipeline intact unless separately approved.

## Plan

Group sprites by co-use and delivery lifetime using [categorization examples](references/categorization-patterns.md). Distinguish built-in startup UI from optional Addressables groups. Check the installed Unity version, active packer mode and existing atlas GUIDs first. Record the current import settings. Choose padding, max texture size, alpha handling and compression per platform. Compare memory and draw calls on mobile.

## 🚨 CRITICAL: Sprite Source Location Restriction

**ONLY add sprites from the project's Assets folder. NEVER add sprites from Unity built-in assets, packages, or external locations.** Unity built-in assets cannot be packed into SpriteAtlas, and package assets may cause import/dependency issues.

## Critical V2 Architecture

| Context | Component | Purpose | Allowed Usage |
|---------|-----------|---------|---------------|
| **Editor Authoring** | `SpriteAtlasAsset` | Add/remove sprites/folders; store metadata | ✅ Editor scripts only |
| **Editor Settings** | `SpriteAtlasImporter` | Configure texture, packing, platform settings | ✅ Editor scripts only |
| **Editor Packing** | `SpriteAtlasUtility.PackAtlases()` | *Optional* editor preview packing (not for build) | ⚠ Only for preview; atlases auto-pack at build |
| **Runtime** | `SpriteAtlas` | Query packed sprites (read-only) | ✅ Runtime scripts only |
| **Runtime Loading** | `SpriteAtlasManager` | Dynamic loading callbacks | ✅ Runtime scripts only |

### Forbidden Cross-Context Usage (Common Error Sources)

| ❌ Invalid Pattern | ✅ Correct Pattern |
|--------------------|-------------------|
| `new SpriteAtlas()` in editor code | Use `SpriteAtlasAsset` + `SpriteAtlasImporter` |
| `AssetDatabase.LoadAssetAtPath<SpriteAtlas>(...)` in editor | Use `SpriteAtlasAsset.Load(...)` |
| `SpriteAtlasAsset.GetPackables()` in editor | Use `SpriteAtlas.GetPackables()` |
| Modifying `SpriteAtlas` in editor scripts | Modify `SpriteAtlasAsset` → reimport → use `SpriteAtlasImporter` |
| Create variants from original packable objects (sprites/folders) | Creating variants from a Master runtime `SpriteAtlas` |

**NEVER script against `SpriteAtlas` in editor code** — it is *only* for runtime use in V2 except for GetPackables.

## Apply only the agreed file list

Resolve paths under the chosen Assets subfolder and reject links, traversal, packages and external files. Stage new assets at unused paths. Preserve existing GUIDs and meta files. Never delete an atlas to recreate it. Skip collisions and stop on unexpected input. Update individual importers only for the approved paths. Keep generated Editor code out of player assemblies. Avoid directory-wide saves, automatic prebuild hooks and changes to unrelated importers.

## Verify

Compare the resulting asset and meta diff against the plan. Reimport only the approved atlases and verify packable membership, variant scales and texture sizes for the intended build target. Check sprite binding and preview at the target DPI. Record sprite counts and any dropped references or seams. Stop on a mismatch and present a scoped recovery plan.
