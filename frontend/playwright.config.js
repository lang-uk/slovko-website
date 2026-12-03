import { defineConfig, devices } from '@playwright/test';

const publicURL = process.env.SLOVKO_TEST_URL;

export default defineConfig({
  testDir: './tests',
  ...(publicURL && { testMatch: ['**/english.spec.js', '**/public-links.spec.js', '**/microformats.spec.js', '**/structured-data.spec.js'] }),
  reporter: 'list',
  use: { baseURL: publicURL || 'http://127.0.0.1:8876', trace: 'retain-on-failure' },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'], viewport: { width: 1280, height: 850 } } },
    { name: 'mobile', use: { ...devices['Pixel 7'], defaultBrowserType: 'chromium' } },
  ],
  webServer: publicURL ? undefined : {
    command: 'uv run --frozen manage.py runserver 127.0.0.1:8876 --noreload',
    cwd: '..',
    url: 'http://127.0.0.1:8876/api/v1/dataset',
    reuseExistingServer: false,
  },
});
