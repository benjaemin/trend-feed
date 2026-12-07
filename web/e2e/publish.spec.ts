import { test, expect, type Page } from '@playwright/test';
import { copyFileSync, existsSync, readFileSync, writeFileSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, resolve } from 'node:path';
import { atKst, LATEST, nextDay, shortDate, warmUp } from './helpers';

// 새 날짜가 발행된 상황을 흉내 낸다: 미리보기 서버가 읽는 dist/data를 바꿔 쓰고, 끝나면 되돌린다.
// 서비스 워커 요청은 page.route로 가로챌 수 없어서 파일을 직접 바꾼다.
const here = dirname(fileURLToPath(import.meta.url));
const dataDir = resolve(here, '../dist/data');
const NEW = nextDay(LATEST); // 고정 데이터 다음 날이 새로 발행된다
const backup = (f: string) => copyFileSync(resolve(dataDir, f), resolve(dataDir, f + '.bak'));

test.use({ serviceWorkers: 'allow' });
test.describe.configure({ mode: 'serial' });

test.beforeAll(() => {
  backup('dates.json');
  backup('index.json');
});

test.afterAll(() => {
  // beforeAll이 중간에 실패해도 남은 것만 되돌린다(T13)
  for (const f of ['dates.json', 'index.json']) {
    const bak = resolve(dataDir, f + '.bak');
    if (!existsSync(bak)) continue;
    copyFileSync(bak, resolve(dataDir, f));
    rmSync(bak);
  }
  rmSync(resolve(dataDir, `${NEW}.json`), { force: true });
});

test.beforeEach(async ({ page }) => {
  // 시계를 새 날짜 05:30(발행 전)으로 고정: 실제 오늘과 상관없이 '어제 피드 → 06:00 발행' 흐름이 된다
  await atKst(page, NEW, '05:30:00');
});

function publishNew() {
  const feed = JSON.parse(readFileSync(resolve(dataDir, `${LATEST}.json`), 'utf8'));
  feed.date = NEW;
  writeFileSync(resolve(dataDir, `${NEW}.json`), JSON.stringify(feed));
  const dates = JSON.parse(readFileSync(resolve(dataDir, 'dates.json.bak'), 'utf8')) as string[];
  writeFileSync(resolve(dataDir, 'dates.json'), JSON.stringify([NEW, ...dates]));
}

const pull = (page: Page) =>
  page.evaluate(async () => {
    const host = document.querySelector('[data-ptr]')!;
    const mk = (t: string, y: number) => {
      const pt = new Touch({ identifier: 1, target: host, clientX: 195, clientY: y });
      host.dispatchEvent(new TouchEvent(t, { bubbles: true, cancelable: true, touches: t === 'touchend' ? [] : [pt], changedTouches: [pt] }));
    };
    mk('touchstart', 100);
    mk('touchmove', 300);
    mk('touchend', 300);
  });

test('새 날짜가 발행되면 온라인에서 당겨서 새로고침으로 바로 보이고, 오프라인에서도 남는다', async ({ page, context }) => {
  await warmUp(page); // 어제 상태로 저장본이 채워진 상태
  await expect(page.locator('.page-title .date')).toContainText(shortDate(LATEST));

  publishNew(); // 06:00 발행
  await pull(page);
  await expect(page.locator('.page-title .date')).toContainText(shortDate(NEW), { timeout: 10_000 });

  // 새로 열어도(저장본이 먼저 나오는 길이 아니라) 새 날짜
  await page.reload();
  await page.waitForSelector('[data-view="today"][data-ready="true"]');
  await expect(page.locator('.page-title .date')).toContainText(shortDate(NEW));

  // 오프라인에서도 새 날짜가 저장돼 있다
  await context.setOffline(true);
  await page.reload();
  await page.waitForSelector('[data-view="today"][data-ready="true"]');
  await expect(page.locator('.page-title .date')).toContainText(shortDate(NEW));
  await expect(page.locator('[data-card-id]').first()).toBeVisible();
});
