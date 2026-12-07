import { expect, type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, resolve } from 'node:path';

// e2e 고정 데이터(e2e/fixtures/data). use-fixture.mjs가 dist/data에 복사한다.
const here = dirname(fileURLToPath(import.meta.url));
export const FIXTURE_DIR = resolve(here, 'fixtures/data');
export const FIXTURE_DATES = JSON.parse(readFileSync(resolve(FIXTURE_DIR, 'dates.json'), 'utf8')) as string[];
/** 고정 데이터의 가장 최근 날짜 */
export const LATEST = FIXTURE_DATES[0];

/** 날짜에 하루를 더한다(YYYY-MM-DD). */
export function nextDay(date: string): string {
  const d = new Date(`${date}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + 1);
  return d.toISOString().slice(0, 10);
}

/** 화면 제목에 나오는 날짜 모양(12/6) */
export const shortDate = (date: string) => `${Number(date.slice(5, 7))}/${Number(date.slice(8, 10))}`;

/** 페이지 시계를 한국 시간 그날 아침 9시로 고정한다. 실제 오늘 날짜와 상관없이 같은 화면이 나온다. */
export async function atKst(page: Page, date: string = LATEST, time = '09:00:00') {
  await page.clock.setFixedTime(new Date(`${date}T${time}+09:00`));
}

/** 서비스 워커가 페이지를 잡고, 최근 피드가 tf-data 캐시에 들어갈 때까지 기다린다. */
export async function warmUp(page: Page) {
  await page.goto('#/today');
  await page.waitForSelector('[data-view="today"][data-ready="true"]');
  await page.evaluate(() => navigator.serviceWorker.ready);
  for (let i = 0; i < 5; i++) {
    if (await page.evaluate(() => !!navigator.serviceWorker.controller)) break;
    await page.reload();
    await page.waitForSelector('[data-view="today"][data-ready="true"]');
  }
  expect(await page.evaluate(() => !!navigator.serviceWorker.controller)).toBe(true);
  const want = ['dates.json', 'index.json', `${LATEST}.json`];
  await expect
    .poll(
      () =>
        page.evaluate(async (names) => {
          const keys = (await (await caches.open('tf-data')).keys()).map((r) => new URL(r.url).pathname);
          return names.every((n) => keys.some((k) => k.endsWith('/data/' + n)));
        }, want),
      { timeout: 15_000 },
    )
    .toBe(true);
}
