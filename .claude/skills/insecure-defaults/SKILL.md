---
name: insecure-defaults
description: Audit code for insecure defaults (fallback secrets, default credentials, fail-open switches, weak crypto, permissive access, debug leakage). Use before committing config, auth, CORS, SSRF or secret-handling code.
---

# Insecure defaults (adapted)

Adapted from Trail of Bits `plugins/insecure-defaults` at commit `c8b8821`
(https://github.com/trailofbits/skills), licensed CC-BY-SA-4.0. The upstream plugin runs a
multi-agent workflow; this adaptation keeps only its reference corpus and runs as a manual checklist,
so no plugin, workflow or hook is installed. This adaptation is shared under CC-BY-SA-4.0.

## How to use

1. Read each file in `references/` for the category you are reviewing.
2. For each candidate in the code, trace it to the security decision it reaches.
   Report it only if the insecure path is reachable with default configuration.
3. Output findings as `file:line — category — why it is reachable — fix`.
