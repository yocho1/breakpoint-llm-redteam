# Agent skills used to build this repo

Copied as plain skill folders (no plugins, no hooks), pinned to the commits reviewed on 2026-12-25.

| Skill | Source | Commit | License | In git? |
|---|---|---|---|---|
| frontend-design, webapp-testing | anthropics/skills | 719bc4d | Apache-2.0 (LICENSE.txt in each folder) | yes |
| test-driven-development, systematic-debugging, verification-before-completion, writing-plans | obra/superpowers | 522986d | MIT (LICENSE-superpowers-MIT.txt) | yes |
| property-based-testing, insecure-defaults (adapted) | trailofbits/skills | c8b8821 | CC-BY-SA-4.0 (LICENSE-trailofbits-CC-BY-SA-4.0.txt) | yes |
| web-design-guidelines, react-best-practices | vercel-labs/agent-skills | 18e8440 | no license file upstream | **no, local only (gitignored)** |

Safety notes from the review:
- `webapp-testing/scripts/with_server.py` uses `shell=True`; only ever pass it our own dev commands.
- superpowers' SessionStart hook, its `brainstorming` server and trailofbits' `modern-python` PATH shims were deliberately not installed.
