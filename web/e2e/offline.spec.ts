import { test, expect, type Page } from '@playwright/test';
import { mkdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, resolve } from 'node:path';

import { atKst, LATEST, nextDay, warmUp } from './helpers';

const here = dirname(fileURLToPath(import.meta.url));
const outDir = resolve(here, '../../docs/results/shots');
const prefix = process.env.SHOT_PREFIX || 'shot';

test.beforeAll(() => mkdirSync(outDir, { recursive: true }));

test.describe('오프라인', () => {
  test.use({ serviceWorkers: 'allow' });

  test('오프라인에서 새로고침해도 최근 피드가 보인다', async ({ page, context }, info) => {
    await atKst(page, nextDay(LATEST)); // 고정 데이터 다음 날 아침: 오늘 피드는 아직 없다
    await warmUp(page);
    await context.setOffline(true);
    await page.reload();
    await page.waitForSelector('[data-view="today"][data-ready="true"]');
    await expect(page.getByRole('heading', { level: 2 }).first()).toBeVisible();
    await expect(page.locator('[data-card-id]').first()).toBeVisible();
    await expect(page.locator('[data-card-id]').first().locator('.title').first()).not.toBeEmpty();
    await expect(page.getByText('오프라인 · 저장된 피드를 보고 있어요')).toBeInViewport(); // 위로 밀려 나가지 않는다
    await expect(page.getByText('최근 피드를 보여 드려요')).toBeVisible(); // 시계가 다음 날이라 최근 피드로 대신한다
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(400); // 배너 슬라이드가 끝나길 기다림
    await page.screenshot({ path: resolve(outDir, `${prefix}-offline-${info.project.name}.png`) });
  });

  test('오프라인에서 보관함·저장 탭이 열린다', async ({ page, context }) => {
    await atKst(page);
    await warmUp(page);
    await context.setOffline(true);
    await page.reload();
    await page.waitForSelector('[data-view="today"][data-ready="true"]');
    await page.getByRole('link', { name: '보관함' }).click();
    await page.waitForSelector('[data-view="archive"][data-ready="true"]');
    await expect(page.locator('a[href^="#/day/"]').first()).toBeVisible();
    await page.getByRole('link', { name: '저장' }).click();
    await page.waitForSelector('[data-view="saved"][data-ready="true"]');
    await expect(page.getByText('저장한 카드가 없어요')).toBeVisible();
    // 보관함에서 지난 날짜 열기
    await page.getByRole('link', { name: '보관함' }).click();
    await page.locator('a[href^="#/day/"]').first().click();
    await page.waitForSelector('[data-view="day"][data-ready="true"]');
    await expect(page.locator('[data-card-id]').first()).toBeVisible();
  });
});

test('오늘 피드가 있으면 최근 피드 배너가 없다', async ({ page }) => {
  await atKst(page, LATEST);
  await page.goto('#/today');
  await page.waitForSelector('[data-view="today"][data-ready="true"]');
  await expect(page.locator('[data-card-id]').first()).toBeVisible();
  await expect(page.getByText('최근 피드를 보여 드려요')).toHaveCount(0);
});

test('당겨서 새로고침 중 스피너 캡처', async ({ page }, info) => {
  await atKst(page);
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.route('**/data/dates.json', async (route) => {
    await new Promise((r) => setTimeout(r, 4000));
    await route.continue();
  });
  await page.goto('#/today');
  await page.waitForSelector('[data-view="today"][data-ready="true"]', { timeout: 15_000 });
  await page.evaluate(() => document.fonts.ready);
  // 이후 새로고침은 빠르게 끝나지 않도록 계속 늦춘다. 터치 이벤트를 직접 만들어 보낸다.
  const touch = (type: string, y: number) =>
    page.evaluate(
      ([t, yy]) => {
        const host = document.querySelector('[data-ptr]')!;
        const pt = new Touch({ identifier: 1, target: host, clientX: 195, clientY: yy as number });
        host.dispatchEvent(
          new TouchEvent(t as string, {
            bubbles: true,
            cancelable: true,
            touches: t === 'touchend' ? [] : [pt],
            changedTouches: [pt],
          }),
        );
      },
      [type, y] as const,
    );

  // 1) 당기는 중(임계 전)
  await touch('touchstart', 100);
  await touch('touchmove', 200);
  await page.screenshot({ path: resolve(outDir, `${prefix}-ptr-pull-${info.project.name}.png`) });
  // 2) 놓으면 스피너
  await touch('touchmove', 300);
  await touch('touchend', 300);
  await expect(page.getByRole('status', { name: '새로고침 중' })).toBeVisible();
  await page.screenshot({ path: resolve(outDir, `${prefix}-ptr-${info.project.name}.png`) });
  // 끝나면 스피너가 사라지고 피드가 그대로 있다
  await expect(page.getByRole('status', { name: '새로고침 중' })).toBeHidden({ timeout: 10_000 });
  await expect(page.locator('[data-card-id]').first()).toBeVisible();
});

test('첫 로딩 스켈레톤 캡처', async ({ page }, info) => {
  test.skip(info.project.name !== 'light', '밝은 화면만 캡처');
  await atKst(page);
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.route('**/data/dates.json', async (route) => {
    await new Promise((r) => setTimeout(r, 5000));
    await route.continue();
  });
  await page.goto('#/today');
  await expect(page.getByRole('status', { name: '불러오는 중' })).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: resolve(outDir, `${prefix}-skeleton-${info.project.name}.png`) });
});
