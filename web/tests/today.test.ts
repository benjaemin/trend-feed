import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import NewsCard from '../src/components/NewsCard.svelte';
import NewsSection from '../src/components/NewsSection.svelte';
import { isRead, isSaved, reloadStore } from '../src/lib/store';
import type { Card, DailyFeed, Section } from '../src/lib/types';
import TodayView from '../src/views/TodayView.svelte';

const DATE = '2026-12-06';

function card(id: string, over: Partial<Card> = {}): Card {
  return {
    id,
    section: 'ai',
    title: `카드 ${id} 제목`,
    url: `https://example.com/${id}`,
    source: '출처',
    published: '2026-12-06T09:00:00+09:00',
    image: null,
    tags: [],
    ...over,
  };
}

const fullAi = card('ai1', {
  title: 'OpenAI가 긴 문서 요약 정확도를 높였다',
  source: 'OpenAI',
  summary: ['첫째 줄', '둘째 줄', '셋째 줄'],
  why: '기획 문서 검토 시간이 줄어든다.',
  terms: [{ term: '컨텍스트 윈도우', desc: '한 번에 읽는 글의 길이' }],
  tags: ['OpenAI', 'LLM'],
});

function feed(sections: Section[], over: Partial<DailyFeed> = {}): DailyFeed {
  return { date: DATE, generated_at: `${DATE}T00:00:00Z`, try_today: null, sections, ...over };
}

function serve(f: DailyFeed) {
  const fn = vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    const name = url.slice(url.lastIndexOf('/') + 1);
    if (name === 'dates.json') return new Response(JSON.stringify([f.date]), { status: 200 });
    if (name === `${f.date}.json`) return new Response(JSON.stringify(f), { status: 200 });
    return new Response('not found', { status: 404 });
  });
  vi.stubGlobal('fetch', fn);
}

const ready = (container: HTMLElement) =>
  waitFor(() => expect(container.querySelector('[data-ready="true"]')).not.toBeNull());

const cardEl = (container: HTMLElement, id: string) =>
  container.querySelector<HTMLElement>(`[data-card-id="${id}"]`)!;

beforeEach(() => {
  localStorage.clear();
  reloadStore();
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('NewsCard', () => {
  it('NewsCard renders title as text', () => {
    const evil = '<img src=x onerror=alert(1)>';
    const { container } = render(NewsCard, { card: card('x1', { title: evil }), size: 'row' });
    expect(screen.getByText(evil)).toBeTruthy();
    expect(container.querySelectorAll('img').length).toBe(0);
  });

  it('NewsCard expands and marks read', async () => {
    render(NewsCard, { card: fullAi, size: 'big' });
    const toggle = screen.getByRole('button', { name: fullAi.title });
    expect(toggle.getAttribute('aria-expanded')).toBe('false');
    expect(screen.queryByText('왜 중요해요')).toBeNull();
    expect(isRead('ai1')).toBe(false);

    await fireEvent.click(toggle);

    expect(toggle.getAttribute('aria-expanded')).toBe('true');
    expect(isRead('ai1')).toBe(true);
    expect(screen.getByText('둘째 줄')).toBeTruthy();
    expect(screen.getByText('왜 중요해요')).toBeTruthy();
    expect(screen.getByText('기획 문서 검토 시간이 줄어든다.')).toBeTruthy();
    expect(screen.getByText('컨텍스트 윈도우')).toBeTruthy();
    expect(screen.getByText('LLM')).toBeTruthy();
    const link = screen.getByRole('link', { name: /원문 보기/ });
    expect(link.getAttribute('href')).toBe(fullAi.url);
    expect(link.getAttribute('target')).toBe('_blank');
    expect(link.getAttribute('rel')).toContain('noopener');
  });

  it('NewsCard shows app_update rows and hides empty fields', async () => {
    const c = card('up1', { section: 'app_update', summary: ['요약'], changed: '사진 편집에 AI 지우개 추가', domain: '사진' });
    render(NewsCard, { card: c, size: 'row' });
    await fireEvent.click(screen.getByRole('button', { name: '카드 up1 제목' }));
    expect(screen.getByText('무엇이 바뀌었나')).toBeTruthy();
    expect(screen.getByText('사진 편집에 AI 지우개 추가')).toBeTruthy();
    expect(screen.getByText('도메인')).toBeTruthy();
    expect(screen.queryByText('쓰인 기술')).toBeNull(); // tech 없음
    expect(screen.queryByText('왜 중요해요')).toBeNull();
  });

  it('NewsCard drops thumb when image fails', async () => {
    const { container } = render(NewsCard, { card: card('i1', { image: 'https://x/a.jpg', source: 'Verge' }), size: 'row' });
    const img = container.querySelector('img')!;
    expect(img.getAttribute('loading')).toBe('lazy');
    await fireEvent.error(img);
    expect(container.querySelector('img')).toBeNull();
    expect(container.querySelector('.thumb')).toBeNull();
  });

  it('NewsCard without image renders text only', () => {
    const { container } = render(NewsCard, { card: card('n1', { image: null, source: 'GeekNews' }), size: 'row' });
    expect(container.querySelector('.thumb')).toBeNull();
    expect(container.querySelector('.ph')).toBeNull();
  });

  it('NewsCard save button toggles saved', async () => {
    render(NewsCard, { card: fullAi, size: 'row' });
    const save = screen.getByRole('button', { name: `${fullAi.title} 저장` });
    expect(save.getAttribute('aria-pressed')).toBe('false');
    await fireEvent.click(save);
    expect(save.getAttribute('aria-pressed')).toBe('true');
    expect(isSaved('ai1')).toBe(true);
    // 저장 버튼은 카드를 펼치지 않는다.
    expect(isRead('ai1')).toBe(false);
  });

  it('NewsCard shows backfill badge', () => {
    render(NewsCard, { card: card('bf', { backfill: true }), size: 'row' });
    expect(screen.getByText('지난 글')).toBeTruthy();
  });
});

describe('NewsSection', () => {
  const ids = (container: HTMLElement, sel: string) =>
    Array.from(container.querySelectorAll<HTMLElement>(sel)).map((e) => e.dataset.cardId);

  it('NewsSection promotes first image card to big slot', () => {
    const cards = [
      card('n1'),
      card('n2'),
      card('i3', { image: 'https://x/3.jpg' }),
      card('n4'),
      card('i5', { image: 'https://x/5.jpg' }),
    ];
    const { container } = render(NewsSection, { title: 'AI 트렌드', cards });
    expect(ids(container, 'article.big')).toEqual(['i3']);
    expect(ids(container, 'article.row')).toEqual(['n1', 'n2', 'n4', 'i5']);
  });

  it('NewsSection keeps order when first card has image or none have one', () => {
    const withImg = [card('i1', { image: 'https://x/1.jpg' }), card('n2'), card('i3', { image: 'https://x/3.jpg' })];
    const a = render(NewsSection, { title: 'A', cards: withImg });
    expect(ids(a.container, 'article.big')).toEqual(['i1']);
    expect(ids(a.container, 'article.row')).toEqual(['n2', 'i3']);
    a.unmount();

    const none = [card('n1'), card('n2')];
    const b = render(NewsSection, { title: 'B', cards: none });
    expect(ids(b.container, 'article.big')).toEqual(['n1']);
    expect(ids(b.container, 'article.row')).toEqual(['n2']);
  });
});

describe('TodayView', () => {
  it('TodayView hides section with no cards', async () => {
    serve(
      feed([
        { id: 'ai', title: 'AI 트렌드', cards: [card('a1')] },
        { id: 'app_update', title: '앱 새 기능', cards: [] },
      ]),
    );
    const { container } = render(TodayView, {});
    await ready(container);
    expect(screen.getByRole('heading', { name: 'AI 트렌드' })).toBeTruthy();
    expect(screen.queryByText('앱 새 기능')).toBeNull();
    const nav = screen.getByRole('navigation', { name: '섹션 바로가기' });
    expect(within(nav).getAllByRole('button').map((b) => b.textContent?.trim())).toEqual(['AI']);
  });

  it('read counter counts expanded cards', async () => {
    serve(
      feed([
        { id: 'ai', title: 'AI 트렌드', cards: [card('a1'), card('a2')] },
        { id: 'pm', title: 'PM 실무', cards: [card('p1', { section: 'pm' })] },
      ]),
    );
    const { container } = render(TodayView, {});
    await ready(container);
    expect(screen.getByText('읽음 0/3')).toBeTruthy();

    const toggle = within(cardEl(container, 'a2')).getByRole('button', { name: '카드 a2 제목' });
    await fireEvent.click(toggle);
    expect(screen.getByText('읽음 1/3')).toBeTruthy();

    await fireEvent.click(toggle); // 접어도 읽음은 그대로
    expect(screen.getByText('읽음 1/3')).toBeTruthy();
  });

  it('TodayView scrolls to and expands focusId card', async () => {
    const spy = vi.spyOn(Element.prototype, 'scrollIntoView').mockImplementation(() => {});
    serve(
      feed([
        { id: 'ai', title: 'AI 트렌드', cards: [card('a1'), card('a2', { image: 'https://x/2.jpg' }), card('a3')] },
        { id: 'app_update', title: '앱 새 기능', cards: [card('u1', { section: 'app_update' })] },
      ]),
    );
    const { container } = render(TodayView, { focusId: 'a3' });
    await ready(container);

    await waitFor(() => expect(spy).toHaveBeenCalled());
    const target = spy.mock.contexts.at(-1) as HTMLElement;
    expect(target.dataset.cardId).toBe('a3');
    expect(spy.mock.calls.at(-1)?.[0]).toEqual({ behavior: 'smooth', block: 'start' });

    const toggle = within(cardEl(container, 'a3')).getByRole('button', { name: '카드 a3 제목' });
    expect(toggle.getAttribute('aria-expanded')).toBe('true');
    expect(isRead('a3')).toBe(true);
    expect(isRead('a1')).toBe(false);
  });

  it('TodayView shows try card and new_apps rank list', async () => {
    serve(
      feed(
        [
          { id: 'ai', title: 'AI 트렌드', cards: [card('a1')] },
          { id: 'new_apps', title: '요즘 뜨는 신규 앱', cards: [card('n1', { section: 'new_apps', title: 'Spyfolio' })] },
        ],
        { try_today: { name: 'Spyfolio', icon: null, reason: '경쟁사 분석', link: 'https://ph.example/spy', card_id: 'n1' } },
      ),
    );
    const { container } = render(TodayView, {});
    await ready(container);
    const go = screen.getByRole('link', { name: /써보기/ });
    expect(go.getAttribute('href')).toBe('https://ph.example/spy');
    expect(go.getAttribute('target')).toBe('_blank');
    expect(screen.getByRole('heading', { name: '요즘 뜨는 신규 앱' })).toBeTruthy();
    expect(cardEl(container, 'n1')).not.toBeNull();
    expect(screen.getByText('읽음 0/2')).toBeTruthy();
  });
});

describe('TodayView resume (I7)', () => {
  function serveDays(days: () => DailyFeed[]) {
    const fn = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      const name = url.slice(url.lastIndexOf('/') + 1);
      const list = days();
      if (name === 'dates.json') return new Response(JSON.stringify(list.map((f) => f.date)), { status: 200 });
      const hit = list.find((f) => name === `${f.date}.json`);
      return hit ? new Response(JSON.stringify(hit), { status: 200 }) : new Response('nf', { status: 404 });
    });
    vi.stubGlobal('fetch', fn);
    return fn;
  }

  const visible = () => {
    Object.defineProperty(document, 'visibilityState', { value: 'visible', configurable: true });
    document.dispatchEvent(new Event('visibilitychange'));
  };

  afterEach(() => {
    vi.useRealTimers();
  });

  it('reloads when the app comes back on a new KST day', async () => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date('2026-12-06T08:00:00+09:00'));
    const d6 = feed([{ id: 'ai', title: 'AI 트렌드', cards: [card('d6')] }]);
    const d7 = feed([{ id: 'ai', title: 'AI 트렌드', cards: [card('d7')] }], {
      date: '2026-12-07',
      generated_at: '2026-12-06T21:00:00Z',
    });
    let days = [d6];
    serveDays(() => days);
    const { container } = render(TodayView, {});
    await ready(container);
    expect(container.querySelector('[data-card-id="d6"]')).not.toBeNull();

    days = [d7, d6];
    vi.setSystemTime(new Date('2026-12-07T07:10:00+09:00'));
    visible();
    await waitFor(() => expect(container.querySelector('[data-card-id="d7"]')).not.toBeNull());
    expect(screen.queryByText(/최근 피드를 보여 드려요/)).toBeNull();
  });

  it('reloads a "준비 중" screen once the feed is published', async () => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date('2026-12-07T05:30:00+09:00'));
    const d6 = feed([{ id: 'ai', title: 'AI 트렌드', cards: [card('d6')] }]);
    const d7 = feed([{ id: 'ai', title: 'AI 트렌드', cards: [card('d7')] }], { date: '2026-12-07' });
    let days = [d6];
    serveDays(() => days);
    const { container } = render(TodayView, {});
    await ready(container);
    expect(screen.getByText(/최근 피드를 보여 드려요/)).toBeTruthy();
    days = [d7, d6];
    vi.setSystemTime(new Date('2026-12-07T06:20:00+09:00'));
    visible();
    await waitFor(() => expect(container.querySelector('[data-card-id="d7"]')).not.toBeNull());
  });

  it('does not refetch when today is already shown', async () => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date('2026-12-06T09:00:00+09:00'));
    const d6 = feed([{ id: 'ai', title: 'AI 트렌드', cards: [card('d6')] }]);
    const fn = serveDays(() => [d6]);
    const { container } = render(TodayView, {});
    await ready(container);
    const before = fn.mock.calls.length;
    visible();
    await new Promise((r) => setTimeout(r, 20));
    expect(fn.mock.calls.length).toBe(before);
  });
});
