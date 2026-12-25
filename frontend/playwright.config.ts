import { defineConfig, devices } from "@playwright/test";
import os from "node:os";
import path from "node:path";

// Both servers are started here, so `npm run test:e2e` is self-contained.
// Ports differ from the dev servers (8000/3000) so tests never touch your local data.
const API_PORT = 8100;
const WEB_PORT = 3100;
// A fresh SQLite file per test session. (In-memory SQLite can't be shared safely between worker threads.)
const DB_FILE = path.join(os.tmpdir(), `breakpoint-e2e-${Date.now()}.db`).replaceAll("\\", "/");

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  fullyParallel: false,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: { baseURL: `http://localhost:${WEB_PORT}`, trace: "retain-on-failure" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "mobile", use: { ...devices["Pixel 7"] }, testMatch: /responsive\.spec\.ts/ },
  ],
  webServer: [
    {
      command: `uv run --directory ../backend uvicorn breakpoint_api.main:app_factory --factory --port ${API_PORT}`,
      url: `http://localhost:${API_PORT}/api/health`,
      reuseExistingServer: false,
      timeout: 120_000,
      env: {
        DATABASE_URL: `sqlite:///${DB_FILE}`,
        LLM_PROVIDER: "demo",
        CORS_ORIGINS: `http://localhost:${WEB_PORT}`,
        RUN_RATE_LIMIT_PER_MINUTE: "100",
        LOG_LEVEL: "WARNING",
      },
    },
    {
      command: process.env.CI ? `npx next start -p ${WEB_PORT}` : `npx next dev -p ${WEB_PORT}`,
      url: `http://localhost:${WEB_PORT}`,
      reuseExistingServer: false,
      timeout: 180_000,
      env: { NEXT_PUBLIC_API_URL: `http://localhost:${API_PORT}` },
    },
  ],
});
