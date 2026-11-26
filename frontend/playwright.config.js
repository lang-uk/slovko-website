import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './tests',
  reporter: 'list',
  use: { baseURL: 'http://127.0.0.1:8876', trace: 'retain-on-failure' },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'], viewport: { width: 1280, height: 850 } } },
    { name: 'mobile', use: { ...devices['Pixel 7'], defaultBrowserType: 'chromium' } },
  ],
  webServer: {
    command: 'uv run --frozen manage.py runserver 127.0.0.1:8876 --noreload',
    cwd: '..',
    url: 'http://127.0.0.1:8876/api/v1/dataset',
    reuseExistingServer: false,
  },
});
