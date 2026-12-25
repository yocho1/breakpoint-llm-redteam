# Deploying BreakPoint

Frontend on **Vercel**, API and PostgreSQL on **Render** (free tiers). Everything below needs your own logins,
so these steps are for you to run. Nothing here costs money unless you choose a paid plan or add an LLM key.

Free-tier limits to know: Render's free web service sleeps after ~15 minutes idle, so the first request after
a pause can take up to a minute. Render's free PostgreSQL expires after a limited period (check Render's current
policy); recreate it from the Blueprint when it does.

## 1. API and database on Render

1. Sign in at https://dashboard.render.com with GitHub.
2. **New → Blueprint**, pick `yocho1/breakpoint-llm-redteam`. Render reads `render.yaml` and proposes
   `breakpoint-db` (PostgreSQL) and `breakpoint-api` (Docker web service).
3. When asked for `CORS_ORIGINS`, enter a placeholder such as `https://example.com` for now. Leave
   `ANTHROPIC_API_KEY` and `OPENAI_API_KEY` empty to stay in demo mode.
4. Click **Apply**. Wait for the deploy to go green, then open
   `https://<your-api>.onrender.com/api/health`. You should see `{"status":"ok"}`.

## 2. Frontend on Vercel

1. Sign in at https://vercel.com with GitHub. **Add New → Project**, import `yocho1/breakpoint-llm-redteam`.
2. Set **Root Directory** to `frontend`. Framework preset: Next.js (auto-detected).
3. Add the environment variable `NEXT_PUBLIC_API_URL` = `https://<your-api>.onrender.com` (no trailing slash).
4. Deploy. Note the URL, e.g. `https://breakpoint-xyz.vercel.app`.

## 3. Connect them

1. In Render → `breakpoint-api` → **Environment**, set `CORS_ORIGINS` to your Vercel URL exactly
   (e.g. `https://breakpoint-xyz.vercel.app`). Save; Render redeploys.
2. Open the Vercel URL and click **Run the before and after demo**. If you see "Can't reach the BreakPoint API",
   check `NEXT_PUBLIC_API_URL` (Vercel needs a redeploy after changing it) and `CORS_ORIGINS`.

## 4. Optional: a real model

Only after setting a spending limit with the provider:

- Render → Environment: `LLM_PROVIDER=anthropic`, `ANTHROPIC_API_KEY=...` (optionally `LLM_MODEL`), or
  `LLM_PROVIDER=openai`, `OPENAI_API_KEY=...`, `LLM_MODEL=<model id>`.
- For cost figures, set `LLM_PRICE_INPUT_PER_MTOK` and `LLM_PRICE_OUTPUT_PER_MTOK` from the provider's current
  pricing page. Without them BreakPoint shows cost as "n/a" instead of guessing.

A public demo with a real key lets anyone spend your credits: keep `RUN_RATE_LIMIT_PER_MINUTE` low, or keep
the public deployment in demo mode and use a real key only locally.

## Running locally without Docker

```bash
cd backend && uv sync && uv run uvicorn breakpoint_api.main:app_factory --factory --reload   # :8000, SQLite
cd frontend && npm ci && npm run dev                                                          # :3000
```

## Docker Compose

```bash
cp .env.example .env    # set POSTGRES_PASSWORD
docker compose up --build
```
