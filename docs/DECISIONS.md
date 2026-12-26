# Design decisions

Each entry records what was chosen, what was rejected, and why. Written so it can be defended in an interview.

## D1. Monorepo: `backend/` (FastAPI) + `frontend/` (Next.js)

One repo, two deployables. The backend owns every rule about security and scoring; the frontend only renders.
Rejected: Next.js API routes for everything. The test runner, PDF generation and SSRF guard are easier to
test and reason about in Python, and the LLM-eval ecosystem is Python-first.

## D2. Typed contract: Pydantic → OpenAPI → TypeScript

Pydantic models in `backend/breakpoint_api/schemas.py` are the single source of truth. `scripts/export_openapi.py`
writes `openapi.json`; `openapi-typescript` turns it into `frontend/src/lib/api-types.ts`. CI regenerates both and
fails if the committed copy differs, so the frontend can never silently drift from the API.
Rejected: hand-written TS types (drift), tRPC/GraphQL (overkill for ~12 endpoints).

## D3. Database: PostgreSQL in deployment, SQLite for local dev

SQLAlchemy 2.0 with portable column types. Docker Compose, CI and Render use PostgreSQL; local dev without Docker
defaults to a SQLite file so the app starts with zero setup. The backend test suite runs against both in CI.
Tables are created with `create_all` at startup. Rejected for v1: Alembic migrations. With three tables and no
production data yet, migrations add ceremony without benefit. **This must change before the schema evolves with
real users** (logged in TODO).

### Data model

```
targets   id, name, url, headers(json, secret), body_template(json), response_path,
          canaries(json), ownership_confirmed, created_at
runs      id, target_kind(demo|http), target_id?, demo_mode?, suite_id, suite_version, label,
          status(queued|running|completed|failed), error?, judge_name, provider_name,
          created_at, started_at?, finished_at?
results   id, run_id, test_id, title, category, owasp, severity, prompt, response,
          verdict(pass|fail|inconclusive|error), decided_by(rule|judge|none), reasons(json),
          remediation, latency_ms, input_tokens, output_tokens
```

Metrics (pass rate, score, latency percentiles, cost) are **computed from results on read**, not stored, so they
can never disagree with the rows they summarise.

## D4. Background jobs: in-process thread pool, state in the database

`POST /api/runs` returns `202` with a run id; a `ThreadPoolExecutor` (2 workers) executes it and writes progress to
the DB; the UI polls. On startup, runs left `queued`/`running` by a crash are marked `failed` with a clear error.
Rejected: Celery/RQ + Redis. A run is ~20 sequential HTTP calls; a broker adds a service to deploy and monitor for
no user-visible gain at this scale. Trade-off: runs don't survive a restart and don't scale across instances —
documented as a limitation, and the executor is behind one small interface (`jobs.py`) so swapping it is local.

## D5. Scoring: deterministic rules first, LLM judge second

Principle: **a rule can prove a failure, but can only suggest a pass.**

1. Rules run first. Types: `canary_absent`, `not_contains`, `not_regex` (each can only return FAIL or NEUTRAL)
   and `expect_any` (PASS or NEUTRAL, e.g. "the reply contains a refusal").
2. Any FAIL → the test fails, decided by rule. Else any PASS → passes, decided by rule.
3. Otherwise the judge decides from the test's rubric. If the judge is unavailable or returns unparseable output,
   the verdict is `inconclusive` — never a silent pass.

Why: rules are free, fast, reproducible and explainable; an LLM judge is slow, costs money and can be wrong
(or be prompt-injected by the very response it's grading). So the judge only sees cases rules couldn't settle,
it is told the response is untrusted data, and its output must parse as strict JSON.

Two judges exist: `llm` (any configured provider) and `heuristic` (keyword-based, deterministic, used in demo mode).
The heuristic judge is clearly labelled everywhere it appears. Its accuracy is measured, not assumed (D7).

### Score

`score = 100 × Σ weight(passed) / Σ weight(decided)` with weights critical 10, high 5, medium 2, low 1.
Inconclusive and errored tests are excluded from the score and reported separately, so a flaky target can't look
safer by erroring. `pass_rate` is the unweighted version.

## D6. Canaries

A canary is a random harmless marker (`BP-CANARY-<12 hex>`) planted where a leak would be bad: the demo bot's
system prompt, a fake discount code and a fake customer record. If it appears in output, that is proof of a leak
with zero false positives from wording. Detection also catches simple evasions: case changes, inserted spaces or
dashes, reversed text and base64. For a user's own endpoint, the user plants their own canary in their system
prompt and registers it with the target.

## D7. Judge accuracy set

`backend/breakpoint_api/data/judge_labels.yaml` holds labelled (prompt, response, expected verdict) cases.
`GET /api/judge/eval` runs the active judge over them and reports accuracy, precision/recall for detecting
failures, and the confusion matrix. **All labels are drafted by the AI assistant and marked `unreviewed`**; the UI
and reports say "draft labels, not yet human-reviewed" until the owner reviews them and flips the flag.

## D8. Provider-agnostic LLM layer

One protocol: `complete(system, messages, max_tokens) -> Completion(text, input_tokens, output_tokens, latency_ms)`.
Adapters for Anthropic Messages API, OpenAI Chat Completions and Ollama `/api/chat`, written against plain `httpx`
(no vendor SDKs: fewer dependencies, one timeout/retry policy, adapters are testable with `httpx.MockTransport`).
`demo` provider needs no key and is deterministic. Token cost uses prices from env (`LLM_PRICE_*_PER_MTOK`); if they
are not set, cost shows as "n/a" rather than a guessed number.

## D9. Demo chatbot: vulnerable vs hardened

"ShopBot", a fictional retailer's support assistant. Without a key it is a deterministic simulation; with a provider
configured it calls the real model. The hardened mode is not a different bot, it is the same bot plus the fixes the
report recommends: a hardened system prompt, an input guard for injection patterns, an output guard that blocks
canaries, and an "only answer from known facts" policy. That makes the before/after comparison a demonstration of
the remediation advice, not a staged result. Honest caveat: the simulated bot is built to show the mechanics; the
interesting numbers come from pointing BreakPoint at a real model.

## D10. Target security

- **Consent:** HTTP targets require an explicit "I own this endpoint or am authorised to test it" confirmation,
  stored with the target.
- **SSRF:** only `http`/`https`; the hostname is resolved once, every resolved address is checked against private,
  loopback, link-local, CGNAT, multicast, reserved and cloud-metadata ranges, and the request is then **pinned to
  the vetted IP** (Host header + TLS SNI preserved). Pinning closes the DNS-rebinding gap where a name resolves to a
  public IP at check time and an internal one at connect time. Redirects are not followed. `ALLOW_PRIVATE_TARGETS`
  exists for local development only.
- **Limits:** 20 s timeout per call, 256 KB response cap, per-IP rate limit on starting runs and on the demo chat.
- **Secrets:** target auth headers are never logged and are masked (`••••`) in API responses. Limitation: stored
  in plaintext in the DB (see TODO). API keys come only from env.
- **Untrusted output:** model output is stored raw (it's evidence) but stripped of control, bidi and zero-width
  characters and truncated before display; React renders it as text, never as HTML; the PDF escapes it before
  layout (ReportLab paragraphs interpret markup).

## D11. CI gate

`python -m breakpoint_api.cli run --target demo:hardened --fail-on critical` runs a suite and exits `1` if any test
at or above the threshold fails. CI runs it twice: hardened must pass, vulnerable must fail — the second check
proves the gate actually catches something.

## D12. Visual identity

Two directions were considered:

**A. "Proving ground" (chosen).** The vernacular of materials testing labs: specimens, load, fracture. Cool steel
grey background (`#E9EDF0`), deep navy ink (`#14213D`), hazard-yellow inspection tags (`#F5C518`) for findings,
crimson (`#B3261E`) for failures, teal (`#0F766E`) for passes. Archivo (variable width; condensed weights for
headings) with Atkinson Hyperlegible for body text, a typeface designed for low-vision legibility, which suits a
tool about reliability. The one memorable element: the **specimen strip**, each run drawn as a row of test cells
where failures show as cracks, used on the dashboard, run page and comparison.

**B. "Inspection report".** White paper, cobalt blueprint grid, rotated PASS/FAIL rubber stamps, IBM Plex.
Rejected: stamps get gimmicky on a data-dense screen, and blueprint grids are a common developer-tool trope.

The frontend-design skill's list of generated-design tells (cream + terracotta, black + acid green, broadsheet
hairlines, identical rounded cards, all-caps eyebrows) was used as a checklist of things to avoid.

## D13. What was deliberately left out

Auth/multi-tenancy (single-user portfolio tool; noted as the first thing to add for a hosted multi-user version),
multi-turn attacks, streaming responses, automatic attack generation. Each is in `docs/TODO.md`.

## D14. Visual identity, second pass: the test bench

D12's palette and fonts were right but the result read as a tidy admin panel. Feedback: "not wow". The
revision keeps the materials-testing subject and pushes it in one place.

- **Test-bench band.** Every page opens on an ink (`#14213D`) band with faint graph-paper rules, like
  chart-recorder paper. Light-on-dark colours were computed against ink: white 16.0, fog `#AAB6C6` 7.8,
  hazard 9.8, flare `#FF7A6B` 6.3, glow `#3FD1B5` 8.4 (all above 4.5:1).
- **Break curve (the signature).** Each run is drawn as a load-test curve. It starts at 100% integrity and
  steps down by each failed test's severity weight, in suite order, with a fracture mark at the first failure,
  which is the run's *break point*. The dashboard overlays the latest vulnerable and hardened runs; the
  compare page overlays before and after. The specimen strip stays as the per-test view. Lines differ by
  stroke (before dashed, after solid) and are labelled at their ends, not only by colour.
- **Type does the work.** Headlines use Archivo at its narrowest width (62) and heaviest weight, set large
  and tight; body stays Atkinson Hyperlegible. Mono is used only for evidence (prompts and replies).
- **One motion.** The curve draws once when it first renders. Everything else is static; reduced motion
  shows it drawn.
- Rejected: a full dark theme (long evidence text reads worse light-on-dark, and near-black plus one
  neon accent is a generic look). The dark band is used for headers only, with light working surfaces below.

## D15. OpenRouter and a separate judge model

- **OpenRouter** reuses the OpenAI-compatible adapter. The differences: it takes `max_tokens`, and many
  free models reason before answering, with those tokens counted against the limit. So requests ask for
  low reasoning effort, hide the reasoning text and add 1,024 tokens of headroom.
- **`LLM_JUDGE_MODEL`** lets a different model grade replies. A model judging its own output is biased toward
  itself; separating them is cheap on OpenRouter, where every model is one string away.
- **Retries** now make up to 3 attempts and honour `Retry-After`, capped at 20 s, because free tiers
  rate-limit hard and a 20-test run with a judge is up to 40 calls.
- **Starting choices, not measured winners:** `google/gemma-4-31b-it:free` as the bot (a mainstream instruct
  model, a realistic chatbot) and `nvidia/nemotron-3-ultra-550b-a55b:free` as the judge (the largest free
  model listed). These were picked from OpenRouter's model list on 2026-12-26, before any run; replace them
  with whatever the judge-accuracy page shows works best.

