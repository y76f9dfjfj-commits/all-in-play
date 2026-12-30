import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "e2e",
  timeout: 90000,
  workers: 1,
  expect: { timeout: 6000 },
  use: { actionTimeout: 6500, baseURL: "http://127.0.0.1:8766" },
  webServer: {
    command: "cd .. && .venv/bin/python -m backend.tests.server",
    url: "http://127.0.0.1:8766/health",
  },
  projects: [
    { name: "chromium", use: { browserName: "chromium" } },
    { name: "webkit", use: { browserName: "webkit" } },
  ],
});
