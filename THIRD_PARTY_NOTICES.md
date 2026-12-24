# Third-party notices

Skills under `plugins/business`, `plugins/c-level`, `plugins/design`,
`plugins/engineering`, `plugins/security`, `plugins/finance`, `plugins/growth`,
`plugins/landing-cro`, `plugins/pm` and `plugins/product` are vendored, with the two exceptions below, from
[alirezarezvani/claude-skills](https://github.com/alirezarezvani/claude-skills)
(see `sources.lock` for the exact pinned commit and per-skill mapping) and are
redistributed under the MIT License reproduced below.

Two engineering skills use the same MIT permission notice and warranty disclaimer below.

- `verification-before-completion` — Copyright (c) 2025 Jesse Vincent. [Superpowers](https://github.com/obra/superpowers)
- `source-driven-development` — Copyright (c) 2025 Addy Osmani. [Agent Skills](https://github.com/addyosmani/agent-skills)

The `game-dev` plugin includes the following upstream work. License texts and the game mechanism framework attribution ship inside [the plugin](plugins/game-dev/licenses/).

- `create-game-assets`, `performance-optimization` and `web-game-playtest` are adapted from [awesome-gamedev-agent-skills](https://github.com/gamedev-skills/awesome-gamedev-agent-skills). Copyright 2026 Abhishek Barali and contributors, Apache-2.0. Local changes replace external raster dependencies, constrain scene loading and isolate browser tests. See [NOTICE](plugins/game-dev/licenses/gamedev-skills-NOTICE) and [LICENSE](plugins/game-dev/licenses/gamedev-skills-LICENSE).
- `android-profiler` and `bitmap-memory-analyzer` adapt Google LLC's [Android skills](https://github.com/android/skills) for local analysis and aggregate counters. See the [Apache-2.0 license](plugins/game-dev/licenses/android-LICENSE.txt).
- `instrument-game-telemetry` and `manage-sprite-atlas` use selected material from [Unity Skills](https://github.com/Unity-Technologies/skills), © 2026 Unity Technologies, for Unity-dependent projects under the [Unity Companion License](plugins/game-dev/licenses/Unity-Technologies-LICENSE.md). The hub limits cloud actions and asset writes.
- `game-universe-studio` and `mobile-release` come from [alirezarezvani/claude-skills](https://github.com/alirezarezvani/claude-skills) under MIT.
- `gameplay-mechanism-designer` and `game-design-reality-check` are copyright (c) 2026 qiuaoru-coder, under MIT. The mechanism framework draws on the work of 六边形老闪（张鹏）. [Upstream notices](https://github.com/qiuaoru-coder/game-design-agent-skills/blob/main/THIRD_PARTY_NOTICES.md)
- The Unity, Godot, shader, animation systems, game UI, level design and game monetization skills come from the Markdown conversion by omer-metin of Vibeship Spawner Skills, copyright (c) Vibeship (vibeforge1111), under Apache-2.0. [Upstream credits](https://github.com/omer-metin/skills-for-antigravity#origin--quality)
- The six Antigravity Kit skills for 2D, 3D, art, audio, game design and mobile games are copyright (c) 2026 VUDOVN, under MIT. [Antigravity Kit](https://github.com/vudovn/antigravity-kit)

Skills under `plugins/george-core` are original work of this repository's owner, except
the design style descriptors in
`plugins/george-core/skills/design-references/references/catalog.md`, which are
taken from the README of
[VoltAgent/awesome-design-md](https://github.com/VoltAgent/awesome-design-md)
and redistributed under its MIT License, reproduced second below. The
DESIGN.md files themselves are not included; the skill reads them from that
repository at use time.

---

MIT License

Copyright (c) 2025 Alireza Rezvani

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

---

MIT License

Copyright (c) 2026 VoltAgent

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
