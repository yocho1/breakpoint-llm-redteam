# TODO

## Blocked on the owner (needs your login or review)

- [ ] **Deploy** Render (API + Postgres) and Vercel (frontend), following [DEPLOY.md](DEPLOY.md), then add the
      live URL to the README status line.
- [ ] **Review the judge labels** in `backend/breakpoint_api/data/judge_labels.yaml`. Fix any label you disagree
      with, then set `review_status: reviewed`, `reviewed_by` and `reviewed_on`. Until then they must not be
      called hand-labelled.
- [ ] **Finish measuring the LLM judge.** OpenRouter is configured; the first attempt got through 10 of 32
      cases before the free tier's 50 requests per day ran out. Rerun `/judge` after the daily reset (or with
      credits), then quote the numbers.
- [ ] Record the 60-second video ([VIDEO_SCRIPT.md](VIDEO_SCRIPT.md)) and publish the LinkedIn post.

## Next engineering steps

- [ ] Alembic migrations before the schema changes with real data (D3).
- [ ] Encrypt target auth headers at rest (e.g. Fernet with a key from env), or don't persist them.
- [ ] Auth and per-user ownership of targets and runs before any multi-user deployment.
- [ ] Multi-turn attack chains (conversation state per test).
- [ ] A held-out attack set the demo bot was *not* written against, to show where its guards fail.
- [ ] Durable job queue (e.g. a Postgres-backed queue) if runs need to survive restarts or scale out.
- [ ] Add a CSP header to the frontend.
- [ ] `httpx2`: Starlette's TestClient warns that plain `httpx` support is deprecated; migrate tests when stable.

## Known rough edges

- Intermediate commits from the initial build were tested as a whole tree, not one by one; a few early
  commits may not import on their own (e.g. `judge_eval.py` before `schemas.py` existed).
