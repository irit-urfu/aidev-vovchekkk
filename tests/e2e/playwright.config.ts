import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { defineConfig, devices } from '@playwright/test';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '..', '..');

// HTTPS нужен, чтобы браузеры (особенно WebKit) сохраняли Secure-cookie `__Host-tf_sid`
// и `tf_csrf`. Сертификат self-signed генерируется скриптом gen-cert.mjs во временный каталог.
const certsDir = path.join(os.tmpdir(), 'tripflow-e2e-certs');
const keyPath = path.join(certsDir, 'key.pem');
const certPath = path.join(certsDir, 'cert.pem');

const PORT = 8000;
const BASE_URL = `https://localhost:${PORT}`;
const E2E_DATABASE_URL =
  process.env.E2E_DATABASE_URL ?? 'postgresql://postgres@localhost:5432/tripflow_e2e';

const python = path.join(root, '.venv', 'Scripts', 'python.exe');
const genCert = path.join(here, 'gen-cert.mjs');

export default defineConfig({
  testDir: './specs',
  outputDir: 'test-results',
  timeout: 45_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [['list'], ['html', { open: 'never', outputFolder: 'playwright-report' }]],
  use: {
    baseURL: BASE_URL,
    ignoreHTTPSErrors: true,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [
    { name: 'chromium', use: { ...devices['Desktop Chrome'] } },
    { name: 'firefox', use: { ...devices['Desktop Firefox'] } },
    { name: 'webkit', use: { ...devices['Desktop Safari'] } },
  ],
  webServer: {
    command:
      `node "${genCert}" && ` +
      `"${python}" -m db.migrate && ` +
      `"${python}" -m uvicorn backend.app.main:app --host localhost --port ${PORT} ` +
      `--ssl-keyfile "${keyPath}" --ssl-certfile "${certPath}"`,
    url: `${BASE_URL}/health/live`,
    cwd: root,
    ignoreHTTPSErrors: true,
    reuseExistingServer: false,
    timeout: 60_000,
    env: {
      DATABASE_URL: E2E_DATABASE_URL,
      POI_HMAC_SECRET: 'e2e-poi-secret-value-0123456789',
      TRUSTED_ORIGIN: BASE_URL,
      PORT: String(PORT),
      RATE_LIMIT_MULTIPLIER: '1000',
    },
  },
});
