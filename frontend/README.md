# BreakPoint frontend

Next.js (App Router) + TypeScript + Tailwind v4. All data comes from the FastAPI backend at `NEXT_PUBLIC_API_URL`.

```bash
npm ci
npm run dev          # http://localhost:3000
npm run gen:api      # regenerate src/lib/api-types.ts from openapi.json (never edit it by hand)
npm run test:e2e     # Playwright; starts backend and frontend itself
```

See the root README for architecture and design decisions.
