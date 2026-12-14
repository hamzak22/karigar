import { defineConfig } from '@playwright/test'

// Runs its own API (port 8001) and dev server (port 5174), so a normal dev session is left
// alone. The API wipes the database in TEST_DATABASE_URL: see README.md.
const API = 'http://127.0.0.1:8001'

if (!process.env.TEST_DATABASE_URL) {
  throw new Error('Set TEST_DATABASE_URL to a disposable database (its name must end in _test)')
}

export default defineConfig({
  testDir: 'e2e',
  // Its own folder: Playwright empties it, and the unit test results are next to it.
  outputDir: 'test-results/playwright',
  testIgnore: process.env.GUIDE_PICTURES ? [] : 'guide-pictures.spec.ts',
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  retries: 0,
  reporter: [['list'], ['junit', { outputFile: 'test-results/e2e.xml' }]],
  use: {
    baseURL: 'http://127.0.0.1:5174',
    browserName: 'chromium',
    trace: 'retain-on-failure',
  },
  projects: [
    { name: 'phone', use: { viewport: { width: 360, height: 740 }, hasTouch: true } },
    { name: 'desktop', use: { viewport: { width: 1280, height: 800 } } },
  ],
  webServer: [
    {
      command: 'uv run python scripts/e2e_server.py --port 8001 --demo',
      cwd: '../backend',
      url: `${API}/api/health`,
      timeout: 120_000,
    },
    {
      command: 'npx vite --host 127.0.0.1 --port 5174 --strictPort',
      env: { API_PROXY: API },
      url: 'http://127.0.0.1:5174',
    },
  ],
})
