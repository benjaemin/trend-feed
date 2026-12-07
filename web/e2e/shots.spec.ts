import { test, expect, type Page } from '@playwright/test';
import { mkdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, resolve } from 'node:path';
import { atKst, LATEST } from './helpers';

const here = dirname(fileURLToPath(import.meta.url));
const outDir = resolve(here, '../../docs/results/shots');
const prefix = process.env.SHOT_PREFIX || 'shot';
const extra = process.env.SHOT_EXTRA === '1';

const views = ['today', 'archive', 'saved', 'study'] as const;

test.beforeAll(() => mkdirSync(outDir, { recursive: true }));

// 고정 데이터(e2e/fixtures/data)의 날짜 아침으로 시계를 맞춘다. 실제 오늘이 언제든 같은 화면을 찍는다.
test.beforeEach(async ({ page }) => {
  await atKst(page);
});

async function open(page: Page, hash: string, view: string) {
  await page.goto(hash);
  await page.waitForSelector(`[data-view="${view}"][data-ready="true"]`);
  await page.evaluate(() => document.fonts.ready);
}

/** 화면에 보이는 이미지가 다 뜰 때까지 기다린다(깨진 이미지는 자리 표시로 바뀐다). */
async function imagesSettled(page: Page) {
  await page.waitForFunction(
    () => Array.from(document.images).every((img) => img.complete || img.getBoundingClientRect().top > innerHeight),
    undefined,
    { timeout: 10_000 },
  ).catch(() => {});
}

for (const view of views) {
  test(`${view} 화면 캡처`, async ({ page }, info) => {
    const scheme = info.project.name; // light | dark
    await open(page, `#/${view}`, view);
    await expect(page.locator('nav.tabbar')).toBeVisible();
    await imagesSettled(page);
    await page.screenshot({ path: resolve(outDir, `${prefix}-${view}-${scheme}.png`) });
  });
}

// SHOT_EXTRA=1: 펼친 카드와 섹션 이동 캡처. 동작 줄이기를 켜서 전환이 끝난 화면을 바로 찍는다.
// 고정 데이터(e2e/fixtures/data, 12-06 드라이런)는 Gemini 없이 만든 것이라 why·terms·tech 등이 비어 있다. 펼친 화면의 전체 모양을 보려고
// 캡처할 카드에만 원문 내용에서 옮긴 값을 채워 넣는다(앱 코드·데이터 파일은 그대로).
const ENRICH: Record<string, Record<string, unknown>> = {
  // ai 큰 칸 카드 (The Verge, 이미지 있는 첫 카드라 큰 칸으로 올라감)
  f9c8f6bb2c9b: {
    summary: [
      '브루클린 비영리 예술 공간 Pioneer Works가 Palantir 연말 파티를 열었다가 거센 비판을 받고 사과했다.',
      '입주 작가 DJ Haram 등 수십 명의 예술가가 공개적으로 반대했다.',
      '이 여파로 문학 축제 Press Play도 취소됐다.',
    ],
    why: 'AI·데이터 기업과 손잡을 때 생길 수 있는 평판 위험을 보여 주는 사례다.',
    terms: [{ term: 'Palantir', desc: '정부·기업용 데이터 분석 소프트웨어를 만드는 미국 회사' }],
    tags: ['Palantir', '평판', '문화계'],
  },
  // app_update 마지막 카드 (TechCrunch, iPhone Duo 앱)
  '6837082ad86e': {
    summary: [
      'iPhone Duo에 맞춘 앱이 40만 개를 넘었다.',
      '인디 개발자들이 접히는 화면을 살린 앱을 계속 내놓고 있다.',
      'TechCrunch가 그중 8개를 더 골라 소개했다.',
    ],
    changed: '접히는 화면을 두 칸으로 나눠 쓰는 앱 8개가 추가로 소개됐다',
    tech: '폴더블 화면 분할 레이아웃',
    domain: '모바일 · 생산성',
    tags: ['Apple', 'iPhone Duo', '폴더블'],
  },
  // T11: 신규 앱 1·2·4위 why_hot (Product Hunt 한 줄 설명을 풀어 쓴 데모 문장)
  '61aca66540e4': { why_hot: '경쟁 SaaS의 가격·기능 변화를 48시간마다 메일로 정리해 줘서 기획자가 바로 써 볼 만하다.' },
  f4699beda30c: { why_hot: 'PDF 서명, 화이트보드, 다이어그램을 무료로 한곳에서 쓰고 직접 설치할 수도 있다.' },
  '60ab940152b0': { why_hot: '논문이 어떤 연구를 이어받았는지 git 그래프처럼 보여 준다.' },
  // T11: 도입 사례 첫 카드(당근 테크 Slipper). 제목·리드에서 옮긴 데모 문장, 수치는 넣지 않았다.
  '0468022da8bb': {
    company: '당근',
    lead: '당근 모바일실은 앱 빌드·배포·테스트 자동화 같은 개발 환경을 만든다. 이번에는 모바일 앱 디버깅과 테스트를 에이전트에게 맡기는 도구 Slipper를 만들었다.',
    problem: '모바일 앱 버그를 재현하고 확인하려면 개발자가 기기나 시뮬레이터에서 같은 조작을 손으로 반복해야 했다.',
    tech: '앱 화면을 직접 조작하고 로그를 읽는 LLM 에이전트(Slipper)를 개발 환경에 붙였다.',
    result: '개발자가 말로 요청하면 에이전트가 재현·확인 과정을 대신해, 사람은 원인을 고치는 데 집중할 수 있게 됐다.',
  },
  // T11: PM 첫 카드(Lenny's Newsletter). 요약 문장을 세 줄로 나눈 데모.
  '7b997d14009c': {
    author: 'Lenny Rachitsky',
    org: "Lenny's Newsletter",
    points: [
      'Forward deployed engineer(FDE)가 테크 업계에서 가장 빠르게 늘어나는 직무다.',
      '고객 현장에 들어가 AI 제품을 실제 업무에 붙이는 엔지니어 역할이다.',
      'Serval 창업 멤버 Jack Gaul이 일하는 방식과 채용 기준을 이야기한다(94분).',
    ],
  },
};

async function enrichFeed(page: Page) {
  await page.route(/\/data\/\d{4}-\d{2}-\d{2}\.json$/, async (route) => {
    const res = await route.fetch();
    const feed = await res.json();
    for (const s of feed.sections) for (const c of s.cards) Object.assign(c, ENRICH[c.id] ?? {});
    await route.fulfill({ response: res, json: feed });
  });
}

// 신규 앱 줄의 "열기"(보이는 32px + ::after로 44px)와 저장 버튼(44px)의 누름 영역이 겹치면
// 나중에 그려지는 저장 버튼이 이겨서 "열기"가 44px보다 작아진다. 실제 레이아웃으로 확인한다.
test('신규 앱 열기와 저장 누름 영역이 겹치지 않는다', async ({ page }) => {
  await open(page, '#/today', 'today');
  const rows = page.locator('#sec-new_apps [data-card-id]');
  await expect(rows).toHaveCount(10);
  const boxes = await rows.evaluateAll((els) =>
    els.map((row) => {
      row.scrollIntoView({ block: 'center' }); // elementFromPoint는 화면 안에서만 잡힌다
      const go = row.querySelector<HTMLElement>('a.go')!;
      const save = row.querySelector<HTMLElement>('button.save')!;
      const r = go.getBoundingClientRect();
      const a = getComputedStyle(go, '::after');
      const px = (v: string) => parseFloat(v) || 0;
      // ::after는 inset 음수로 바깥까지 늘어난다
      const hit = { top: r.top + px(a.top), bottom: r.bottom - px(a.bottom), left: r.left + px(a.left), right: r.right - px(a.right) };
      const s = save.getBoundingClientRect();
      const midX = (hit.left + hit.right) / 2;
      // 누름 영역 위·아래 끝 1px 안쪽을 눌렀을 때 "열기"가 잡혀야 한다
      const at = (y: number) => document.elementFromPoint(midX, y)?.closest('a.go') === go;
      const rank = row.querySelector<HTMLElement>('.rank')!;
      return {
        rankH: rank.getBoundingClientRect().height, // "10"이 두 줄로 꺾이지 않는다(I6)
        hitH: hit.bottom - hit.top,
        hitW: hit.right - hit.left,
        saveH: s.height,
        overlap: Math.max(0, Math.min(hit.bottom, s.bottom) - Math.max(hit.top, s.top)) *
          Math.max(0, Math.min(hit.right, s.right) - Math.max(hit.left, s.left)),
        topOk: at(hit.top + 1),
        bottomOk: at(hit.bottom - 1),
      };
    }),
  );
  for (const b of boxes) {
    expect(b.rankH).toBeLessThanOrEqual(44);
    expect(b.hitH).toBeGreaterThanOrEqual(44);
    expect(b.hitW).toBeGreaterThanOrEqual(44);
    expect(b.saveH).toBeGreaterThanOrEqual(44);
    expect(b.overlap).toBe(0);
    expect(b.topOk).toBe(true);
    expect(b.bottomOk).toBe(true);
  }
});

if (extra) {
  test.describe('펼친 카드·섹션 이동', () => {
    test.beforeEach(async ({ page }) => {
      await page.emulateMedia({ reducedMotion: 'reduce' });
      await enrichFeed(page);
      await open(page, '#/today', 'today');
    });

    const expandShot = (name: string, id: string) =>
      test(`${name} 캡처`, async ({ page }, info) => {
        const card = page.locator(`[data-card-id="${id}"]`);
        await card.locator('button.hit').click();
        await expect(card.locator('.body')).toBeVisible();
        await card.evaluate((el) => el.scrollIntoView({ block: 'start' }));
        await imagesSettled(page);
        await page.screenshot({ path: resolve(outDir, `${prefix}-${name}-${info.project.name}.png`) });
      });

    expandShot('expanded-ai', 'f9c8f6bb2c9b');
    expandShot('expanded-app', '6837082ad86e');

    const sectionShot = (name: string, sec: string, act?: (page: Page) => Promise<void>, target?: string) =>
      test(`${name} 캡처`, async ({ page }, info) => {
        if (act) await act(page);
        await page.locator(target ?? `#sec-${sec}`).evaluate((el) => el.scrollIntoView({ block: 'start' }));
        await page.waitForTimeout(150);
        await imagesSettled(page);
        await page.screenshot({ path: resolve(outDir, `${prefix}-${name}-${info.project.name}.png`) });
      });

    // 신규 앱: 2위(why_hot 있음)를 펼친 상태
    sectionShot('newapps', 'new_apps', async (page) => {
      await page.locator('[data-card-id="f4699beda30c"] button.hit').click();
      await expect(page.locator('[data-card-id="f4699beda30c"] .why')).toBeVisible();
    });
    sectionShot('adoption', 'adoption');
    sectionShot('adoption-expanded', 'adoption', async (page) => {
      await page.getByRole('button', { name: '이어서 보기' }).first().click();
      await expect(page.locator('[data-card-id="0468022da8bb"] .more.clipped')).toHaveCount(0);
    }, '[data-card-id="0468022da8bb"] .title'); // 펼친 세 칸과 원문 링크가 보이게 제목부터
    sectionShot('pm', 'pm');

    test('섹션 이동 캡처', async ({ page }, info) => {
      const nav = page.getByRole('navigation', { name: '섹션 바로가기' });
      await nav.getByRole('button', { name: '앱 새 기능' }).click();
      await expect(nav.locator('.chip.on')).toHaveText('앱 새 기능');
      await page.waitForTimeout(300);
      await imagesSettled(page);
      await page.screenshot({ path: resolve(outDir, `${prefix}-nav-${info.project.name}.png`) });
    });
  });
}

// T12: 보관함 검색 결과와 저장 탭(저장 카드 3장을 localStorage에 미리 넣고 연다)
if (extra) {
  test('보관함 검색 캡처', async ({ page }, info) => {
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await open(page, '#/archive', 'archive');
    await page.getByRole('searchbox').fill('에이전트');
    await expect(page.getByText(/^검색 결과 \d+개$/)).toBeVisible();
    await page.getByRole('searchbox').blur();
    await page.screenshot({ path: resolve(outDir, `${prefix}-archive-search-${info.project.name}.png`) });
  });

  test('저장 탭 채움 캡처', async ({ page }, info) => {
    await page.emulateMedia({ reducedMotion: 'reduce' });
    const res = await page.request.get(`data/${LATEST}.json`);
    const feed = await res.json();
    const all = feed.sections.flatMap((s: { cards: unknown[] }) => s.cards);
    const pick = [all[0], all[2], all[9]].filter(Boolean);
    await page.addInitScript((cards) => localStorage.setItem('tf:saved', JSON.stringify(cards)), pick);
    await open(page, '#/saved', 'saved');
    await expect(page.locator('li[data-card-id]')).toHaveCount(pick.length);
    await imagesSettled(page);
    await page.screenshot({ path: resolve(outDir, `${prefix}-saved-filled-${info.project.name}.png`) });
  });
}
