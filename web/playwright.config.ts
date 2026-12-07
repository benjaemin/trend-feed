import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  timeout: 30_000,
  reporter: 'list',
  use: {
    baseURL: 'http://localhost:4173/trend-feed/',
    viewport: { width: 390, height: 844 },
    deviceScaleFactor: 3,
    isMobile: true,
    hasTouch: true,
    serviceWorkers: 'block',
  },
  projects: [
    { name: 'light', testIgnore: /publish.spec/, use: { browserName: 'chromium', colorScheme: 'light' } },
    { name: 'dark', testIgnore: /publish.spec/, use: { browserName: 'chromium', colorScheme: 'dark' } },
    // 빌드 결과(dist/data)를 직접 바꾸는 테스트라 다른 테스트가 모두 끝난 뒤 혼자 돈다.
    {
      name: 'publish',
      testMatch: /publish.spec/,
      dependencies: ['light', 'dark'],
      use: { browserName: 'chromium', colorScheme: 'light' },
    },
  ],
  webServer: {
    // e2e는 고정 데이터로 돈다(실제 public/data는 매일 바뀐다). I8
    command: 'npm run build && node e2e/use-fixture.mjs && npx vite preview --port 4173 --strictPort',
    url: 'http://localhost:4173/trend-feed/',
    reuseExistingServer: false,
    timeout: 120_000,
  },
});
