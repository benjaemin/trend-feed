// 읽으며 배우기: 오늘의 읽을거리 카드, 용어 시트, 공부 탭 기록 캡처(docs/results/shots/reading-*.png).
// 고정 데이터(e2e/fixtures/data)와 고정 시계로 돈다. 용어 시트는 목업 ②처럼 한국어 요약을 첫 AI 카드에 넣어 연다(앱 코드는 그대로).
import { test, expect, type Page } from '@playwright/test';
import { mkdirSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { atKst, LATEST } from './helpers';

const here = dirname(fileURLToPath(import.meta.url));
const outDir = resolve(here, '../../docs/results/shots');
const AI_CARD = 'c407319bae08';
const shot = (page: Page, name: string, scheme: string) =>
  page.screenshot({ path: resolve(outDir, `reading-${name}-${scheme}.png`) });

test.beforeAll(() => mkdirSync(outDir, { recursive: true }));

test.beforeEach(async ({ page }) => {
  await atKst(page);
  await page.emulateMedia({ reducedMotion: 'reduce' });
});

async function open(page: Page, hash: string, view: string) {
  await page.goto(hash);
  await page.waitForSelector(`[data-view="${view}"][data-ready="true"]`);
  await page.evaluate(() => document.fonts.ready);
}

test('오늘: 읽을거리 카드가 오늘 써볼 것 바로 아래에 있다', async ({ page }, info) => {
  await open(page, '#/today', 'today');
  const card = page.locator('#sec-reading');
  await expect(card).toBeVisible();
  const tryBox = await page.locator('.try').boundingBox();
  const readBox = await card.boundingBox();
  expect(readBox!.y).toBeGreaterThan(tryBox!.y);
  await expect(page.getByRole('navigation', { name: '섹션 바로가기' }).locator('.chip').first()).toHaveText('읽을거리');
  const done = card.getByRole('button', { name: '다 읽었어요' });
  for (const el of [done, card.getByRole('link', { name: '읽으러 가기' })]) {
    expect((await el.boundingBox())!.height).toBeGreaterThanOrEqual(44);
  }
  await shot(page, 'today', info.project.name);
  await done.click();
  await expect(card.getByRole('button', { name: '읽었어요' })).toHaveAttribute('aria-pressed', 'true');
});

test('용어 시트: 밑줄 용어를 누르면 아래에서 설명이 올라온다', async ({ page }, info) => {
  await page.route(/\/data\/\d{4}-\d{2}-\d{2}\.json$/, async (route) => {
    const res = await route.fetch();
    const feed = await res.json();
    for (const s of feed.sections)
      for (const c of s.cards)
        if (c.id === AI_CARD)
          Object.assign(c, {
            title: '뤼튼, 시리즈 B 추가 유치… 에이전트 기능 강화',
            source: 'ZDNet Korea',
            summary: [
              '뤼튼이 시리즈 B 추가 투자로 누적 500억 원을 확보했다.',
              '회사는 MAU 500만 명을 넘겼고, 내년 BEP 달성을 목표로 한다.',
              '투자금은 AI 에이전트와 RAG 기반 검색 고도화에 쓴다.',
            ],
          });
    await route.fulfill({ response: res, json: feed });
  });
  await open(page, '#/today', 'today');
  const card = page.locator(`[data-card-id="${AI_CARD}"]`);
  await card.locator('button.hit').click();
  await card.evaluate((el) => el.scrollIntoView({ block: 'start' }));
  const term = card.getByRole('button', { name: '용어 설명: 시리즈 B' });
  await expect(term).toBeVisible();
  await term.click();
  const sheet = page.getByRole('dialog');
  await expect(sheet.getByRole('heading', { name: '시리즈 B' })).toBeVisible();
  await page.waitForTimeout(100);
  await shot(page, 'sheet', info.project.name);
  // 관련 용어 칩을 누르면 그 용어로 바뀌고, 배경을 누르면 닫힌다
  const chip = sheet.locator('.rel .chip').first();
  const next = (await chip.textContent())!.trim();
  await chip.click();
  await expect(sheet.getByRole('heading', { level: 2 })).toHaveText(next);
  await page.mouse.click(195, 60);
  await expect(page.getByRole('dialog')).toHaveCount(0);
  const seen = await page.evaluate(() => JSON.parse(localStorage.getItem('tf:terms') ?? '{}'));
  expect(Object.keys(seen)).toEqual(['시리즈 B', next]);
});

test('공부 탭: 만난 용어와 읽은 글', async ({ page }, info) => {
  const res = await page.request.get(`data/${LATEST}.json`);
  const feed = await res.json();
  const reading = feed.sections.find((s: { id: string }) => s.id === 'reading').cards;
  const rec = (c: Record<string, string>, date: string) => ({
    id: c.id, date, title: c.title, url: c.url, source: c.source, kind: c.kind, track: c.track, topic: c.topic,
  });
  await page.addInitScript(
    ({ terms, reads }) => {
      localStorage.setItem('tf:terms', JSON.stringify(terms));
      localStorage.setItem('tf:readings', JSON.stringify(reads));
    },
    {
      terms: { 스테이징: '2026-12-04', RAG: '2026-12-05', 이터레이션: '2026-12-06', '시리즈 B': '2026-12-06' },
      reads: Object.fromEntries(reading.map((c: Record<string, string>, i: number) => [c.id, rec(c, i ? '2026-12-06' : '2026-12-05')])),
    },
  );
  await open(page, '#/study', 'study');
  await expect(page.getByRole('button', { name: /용어 다시 보기/ })).toHaveCount(4);
  await shot(page, 'study', info.project.name);
  await page.getByRole('tab', { name: '읽은 글' }).click();
  await expect(page.locator('.cover li.on')).toHaveCount(2);
  await shot(page, 'study-reads', info.project.name);
});
