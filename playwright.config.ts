import {defineConfig} from '@playwright/test';

export default defineConfig({
  testDir: './tests/web',
  workers: 1,
  retries: 0,
  timeout: 60_000,
  expect: {timeout: 15_000}, // the demo model streams an answer over several seconds
  reporter: 'list',
  outputDir: '.cache/browser-tests',
  use: {browserName: 'chromium', headless: true},
});
