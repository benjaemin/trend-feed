import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import PersonPost from '../src/components/PersonPost.svelte';
import RankList from '../src/components/RankList.svelte';
import StoryCard from '../src/components/StoryCard.svelte';
import { isRead, isSaved, reloadStore } from '../src/lib/store';
import type { Card, DailyFeed, Section } from '../src/lib/types';
import TodayView from '../src/views/TodayView.svelte';

const DATE = '2026-12-06';

function card(id: string, over: Partial<Card> = {}): Card {
  return {
    id,
    section: 'new_apps',
    title: `카드 ${id}`,
    url: `https://example.com/${id}`,
    source: 'Product Hunt',
    published: '2026-12-06T09:00:00+09:00',
    image: null,
    tags: [],
    ...over,
  };
}

/** 신규 앱 10개. rank를 일부러 섞어 넣는다. 짝수 순위는 why_hot이 있고, 홀수 순위는 비어 있다(대체 경로 데이터). */
function apps(): Card[] {
  const list = Array.from({ length: 10 }, (_, i) =>
    card(`app${i + 1}`, {
      title: `앱${i + 1}`,
      rank: i + 1,
      icon: null,
      one_liner: i === 2 ? '' : `한 줄 설명 ${i + 1}`,
      why_hot: (i + 1) % 2 === 0 ? `뜨는 이유 ${i + 1}` : undefined,
      source: i === 9 ? 'App Store' : 'Product Hunt',
    }),
  );
  return [list[3], list[0], list[9], list[1], list[2], list[5], list[4], list[8], list[6], list[7]];
}

const fullStory = card('st1', {
  section: 'adoption',
  title: '당근, 에이전트로 모바일 앱 테스트를 자동화했다',
  source: '당근 테크',
  company: '당근',
  lead: '당근 모바일실은 앱 테스트를 에이전트에게 맡겼다.',
  problem: '수동 회귀 테스트에 매주 이틀이 걸렸다.',
  tech: 'LLM 에이전트와 iOS 시뮬레이터 제어',
  result: '회귀 테스트 시간이 2시간으로 줄었다.',
});

const thinStory = card('st2', {
  section: 'adoption',
  title: '운영자의 시간을 아끼는 AI 에이전트',
  source: '네이버 D2',
  company: '네이버 D2',
  lead: '운영 문의 첫 답변까지 13시간이 걸렸다.',
  problem: '',
  tech: undefined,
  result: '  ',
});

const fullPost = card('pm1', {
  section: 'pm',
  title: 'AI 제품의 평가 지표를 정하는 법',
  source: "Lenny's Newsletter",
  author: '김기획',
  org: '토스',
  points: ['첫째 포인트', '둘째 포인트', '셋째 포인트'],
});

const thinPost = card('pm2', {
  section: 'pm',
  title: 'Community Wisdom',
  source: 'Product Talk',
  author: 'Product Talk',
  org: 'Product Talk',
  points: ['한 줄뿐'],
});

beforeEach(() => {
  localStorage.clear();
  reloadStore();
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const rows = (c: HTMLElement) => Array.from(c.querySelectorAll<HTMLElement>('[data-card-id]'));

describe('RankList', () => {
  it('RankList shows ranks in order', () => {
    const { container } = render(RankList, { title: '요즘 뜨는 신규 앱', cards: apps() });
    const list = rows(container);
    expect(list.length).toBe(10);
    expect(list.map((r) => r.querySelector('.rank')?.textContent?.trim())).toEqual(
      ['1', '2', '3', '4', '5', '6', '7', '8', '9', '10'],
    );
    expect(list.map((r) => r.dataset.cardId)).toEqual(Array.from({ length: 10 }, (_, i) => `app${i + 1}`));
    // 이름·한 줄 설명·출처 칩
    expect(within(list[0]).getByText('앱1')).toBeTruthy();
    expect(within(list[0]).getByText('한 줄 설명 1')).toBeTruthy();
    expect(within(list[0]).getByText('Product Hunt')).toBeTruthy();
    expect(within(list[9]).getByText('App Store')).toBeTruthy();
    // 빈 한 줄 설명은 칸째 숨긴다
    expect(list[2].querySelector('.one-liner')).toBeNull();
  });

  it('RankList highlights top 3', () => {
    const { container } = render(RankList, { title: '신규 앱', cards: apps() });
    const top = rows(container).map((r) => r.querySelector('.rank')!.classList.contains('top'));
    expect(top).toEqual([true, true, true, false, false, false, false, false, false, false]);
  });

  it('RankList row expands why_hot and marks read', async () => {
    const { container } = render(RankList, { title: '신규 앱', cards: apps() });
    const row2 = rows(container)[1];
    const toggle = within(row2).getByRole('button', { name: '앱2' });
    expect(toggle.getAttribute('aria-expanded')).toBe('false');
    expect(screen.queryByText('뜨는 이유 2')).toBeNull();

    await fireEvent.click(toggle);
    expect(toggle.getAttribute('aria-expanded')).toBe('true');
    expect(screen.getByText('뜨는 이유 2')).toBeTruthy();
    expect(isRead('app2')).toBe(true);

    // 열기 링크는 새 탭, 44px 영역
    const open = within(row2).getByRole('link', { name: /열기/ });
    expect(open.getAttribute('href')).toBe('https://example.com/app2');
    expect(open.getAttribute('target')).toBe('_blank');
    expect(open.getAttribute('rel')).toContain('noopener');
  });

  it('RankList row without why_hot marks read without chevron', async () => {
    const { container } = render(RankList, { title: '신규 앱', cards: apps() });
    const row1 = rows(container)[0];
    expect(row1.querySelector('.chev')).toBeNull();
    expect(rows(container)[1].querySelector('.chev')).not.toBeNull();
    const toggle = within(row1).getByRole('button', { name: '앱1' });
    expect(toggle.hasAttribute('aria-expanded')).toBe(false);
    await fireEvent.click(toggle);
    expect(isRead('app1')).toBe(true);
    expect(row1.querySelector('.why')).toBeNull();
  });

  it('RankList save and open do not expand row', async () => {
    const { container } = render(RankList, { title: '신규 앱', cards: apps() });
    const row2 = rows(container)[1];
    await fireEvent.click(within(row2).getByRole('button', { name: '앱2 저장' }));
    expect(isSaved('app2')).toBe(true);
    expect(isRead('app2')).toBe(false);
    expect(within(row2).getByRole('button', { name: '앱2', expanded: false })).toBeTruthy();
  });

  it('RankList shows why-picked label with genre instead of source chip', () => {
    const list = [
      card('t1', { title: '피클', rank: 1, source: 'App Store', trend: '새로 나온 앱', genre: '생산성', why_hot: '이유' }),
      card('t2', { title: 'Claude', rank: 2, source: 'App Store', trend: '순위 새로 진입' }),
      card('t3', { title: '옛 앱', rank: 3, source: 'Product Hunt' }),
    ];
    const { container } = render(RankList, { title: '신규 앱', cards: list });
    const [a, b, c] = rows(container);
    expect(a.querySelector('.meta-row .trend')?.textContent?.trim()).toBe('새로 나온 앱 · 생산성');
    expect(a.querySelector('.src')).toBeNull();
    expect(a.querySelector('.chev')).not.toBeNull(); // 왜 뜨나요는 그대로
    expect(b.querySelector('.trend')?.textContent?.trim()).toBe('순위 새로 진입');
    // 라벨이 없는 지난 피드(Product Hunt)는 출처 칩을 그대로 보인다
    expect(c.querySelector('.trend')).toBeNull();
    expect(within(c).getByText('Product Hunt')).toBeTruthy();
  });

  it('RankList shows plain icon tile when icon missing or broken', async () => {
    const list = [card('i1', { title: 'Spyfolio', rank: 1, icon: null }), card('i2', { title: 'Naksa', rank: 2, icon: 'https://x/n.png' })];
    const { container } = render(RankList, { title: '신규 앱', cards: list });
    const [a, b] = rows(container);
    expect(a.querySelector('.thumb.ph-box')).not.toBeNull();
    expect(a.querySelector('.ph')).toBeNull();
    const img = b.querySelector('img')!;
    expect(img.getAttribute('src')).toBe('https://x/n.png');
    await fireEvent.error(img);
    expect(b.querySelector('img')).toBeNull();
    expect(b.querySelector('.thumb.ph-box')).not.toBeNull();
    expect(b.querySelector('.ph')).toBeNull();
  });
});

describe('StoryCard', () => {
  it('StoryCard shows no hero image (blog thumbnails bake in their own fonts)', () => {
    const { container } = render(StoryCard, { card: { ...fullStory, image: 'https://x/hero.png' } });
    expect(container.querySelector('img')).toBeNull();
    expect(container.querySelector('.hero')).toBeNull();
  });

  it('StoryCard collapsed until 이어서 보기', async () => {
    const { container } = render(StoryCard, { card: fullStory });
    expect(screen.getByText('당근')).toBeTruthy(); // 회사 칩
    expect(screen.getByRole('heading', { name: fullStory.title })).toBeTruthy();
    expect(screen.getByText(fullStory.lead!)).toBeTruthy();

    const more = container.querySelector('.more')!;
    expect(more.classList.contains('clipped')).toBe(true);
    expect(screen.queryByRole('link', { name: /원문/ })).toBeNull();
    expect(isRead('st1')).toBe(false);

    const btn = screen.getByRole('button', { name: '이어서 보기' });
    expect(btn.getAttribute('aria-expanded')).toBe('false');
    await fireEvent.click(btn);

    expect(more.classList.contains('clipped')).toBe(false);
    expect(screen.queryByRole('button', { name: '이어서 보기' })).toBeNull();
    expect(isRead('st1')).toBe(true);
    for (const label of ['어떤 문제였나', '도입한 기술', '결과']) expect(screen.getByText(label)).toBeTruthy();
    expect(screen.getByText(fullStory.result!)).toBeTruthy();
    const link = screen.getByRole('link', { name: /원문/ });
    expect(link.getAttribute('href')).toBe(fullStory.url);
    expect(link.getAttribute('target')).toBe('_blank');
  });

  it('StoryCard moves focus to expanded content', async () => {
    render(StoryCard, { card: fullStory });
    const btn = screen.getByRole('button', { name: '이어서 보기' });
    btn.focus();
    await fireEvent.click(btn);
    // 버튼이 사라져도 키보드·VoiceOver 초점이 펼친 첫 칸 제목으로 옮겨 간다
    await waitFor(() => expect(document.activeElement?.textContent).toBe('어떤 문제였나'));
    expect(document.activeElement?.getAttribute('tabindex')).toBe('-1');
  });

  it('StoryCard with only lead shows 원문 link instead of 이어서 보기', async () => {
    const { container } = render(StoryCard, { card: thinStory });
    expect(screen.getByText(thinStory.lead!)).toBeTruthy();
    expect(screen.queryByRole('button', { name: '이어서 보기' })).toBeNull();
    expect(container.querySelector('.more')).toBeNull();
    expect(screen.queryByText('어떤 문제였나')).toBeNull();
    const link = screen.getByRole('link', { name: /원문/ });
    await fireEvent.click(link);
    expect(isRead('st2')).toBe(true);
  });
});

describe('PersonPost', () => {
  it('PersonPost shows author and 3 points', async () => {
    const { container } = render(PersonPost, { card: fullPost });
    expect(screen.getByText('김기획 · 토스')).toBeTruthy();
    expect(container.querySelector('.avatar')?.textContent?.trim()).toBe('김');
    expect(screen.getByRole('heading', { name: fullPost.title })).toBeTruthy();
    const items = within(container.querySelector('ol.points')!).getAllByRole('listitem');
    expect(items.map((li) => li.textContent?.trim())).toEqual(['첫째 포인트', '둘째 포인트', '셋째 포인트']);

    const link = screen.getByRole('link', { name: /Lenny's Newsletter/ });
    expect(link.getAttribute('href')).toBe(fullPost.url);
    expect(link.getAttribute('target')).toBe('_blank');
    expect(link.getAttribute('rel')).toContain('noopener');
    expect(isRead('pm1')).toBe(false);
    await fireEvent.click(link);
    expect(isRead('pm1')).toBe(true);

    await fireEvent.click(screen.getByRole('button', { name: `${fullPost.title} 저장` }));
    expect(isSaved('pm1')).toBe(true);
  });

  it('PersonPost with same author and org shows name once', () => {
    const { container } = render(PersonPost, { card: thinPost });
    expect(container.querySelector('.who')?.textContent?.trim()).toBe('Product Talk');
    expect(container.querySelectorAll('ol.points li').length).toBe(1);
  });
});

describe('backfill', () => {
  it('backfill card shows 지난 글 badge', () => {
    const a = render(RankList, { title: '신규 앱', cards: [card('b1', { rank: 1, backfill: true }), card('b2', { rank: 2 })] });
    const [r1, r2] = rows(a.container);
    expect(within(r1).getByText('지난 글')).toBeTruthy();
    expect(within(r2).queryByText('지난 글')).toBeNull();
    a.unmount();

    const b = render(StoryCard, { card: { ...fullStory, backfill: true } });
    expect(within(b.container).getByText('지난 글')).toBeTruthy();
    b.unmount();

    const c = render(PersonPost, { card: { ...thinPost, backfill: true } });
    expect(within(c.container).getByText('지난 글')).toBeTruthy();
    c.unmount();

    const d = render(PersonPost, { card: fullPost });
    expect(within(d.container).queryByText('지난 글')).toBeNull();
  });
});

describe('TodayView sections', () => {
  function serve(f: DailyFeed) {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        const name = url.slice(url.lastIndexOf('/') + 1);
        if (name === 'dates.json') return new Response(JSON.stringify([f.date]), { status: 200 });
        if (name === `${f.date}.json`) return new Response(JSON.stringify(f), { status: 200 });
        return new Response('not found', { status: 404 });
      }),
    );
  }
  const feed = (sections: Section[]): DailyFeed => ({ date: DATE, generated_at: `${DATE}T00:00:00Z`, try_today: null, sections });
  const all = () =>
    feed([
      { id: 'ai', title: 'AI 트렌드', cards: [card('a1', { section: 'ai' })] },
      { id: 'new_apps', title: '요즘 뜨는 신규 앱', cards: apps() },
      { id: 'adoption', title: '국내 AI 도입 사례', cards: [fullStory, thinStory] },
      { id: 'pm', title: 'PM 실무', cards: [fullPost, thinPost] },
    ]);
  const ready = (c: HTMLElement) => waitFor(() => expect(c.querySelector('[data-ready="true"]')).not.toBeNull());
  const el = (c: HTMLElement, id: string) => c.querySelector<HTMLElement>(`[data-card-id="${id}"]`)!;

  it('TodayView renders rank, story and post sections and counts them', async () => {
    serve(all());
    const { container } = render(TodayView, {});
    await ready(container);
    for (const t of ['요즘 뜨는 신규 앱', '국내 AI 도입 사례', 'PM 실무']) expect(screen.getByRole('heading', { name: t })).toBeTruthy();
    expect(container.querySelectorAll('#sec-new_apps [data-card-id]').length).toBe(10);
    expect(container.querySelectorAll('#sec-adoption article[data-card-id]').length).toBe(2);
    expect(container.querySelectorAll('#sec-pm article[data-card-id]').length).toBe(2);
    expect(screen.getByText('읽음 0/15')).toBeTruthy();

    await fireEvent.click(within(el(container, 'app4')).getByRole('button', { name: '앱4' }));
    await fireEvent.click(screen.getByRole('button', { name: '이어서 보기' }));
    expect(screen.getByText('읽음 2/15')).toBeTruthy();
  });

  it('TodayView focuses a new_apps row', async () => {
    const spy = vi.spyOn(Element.prototype, 'scrollIntoView').mockImplementation(() => {});
    serve(all());
    const { container } = render(TodayView, { focusId: 'app6' });
    await ready(container);
    await waitFor(() => expect(spy).toHaveBeenCalled());
    expect((spy.mock.contexts.at(-1) as HTMLElement).dataset.cardId).toBe('app6');
    const toggle = within(el(container, 'app6')).getByRole('button', { name: '앱6' });
    expect(toggle.getAttribute('aria-expanded')).toBe('true');
    expect(screen.getByText('뜨는 이유 6')).toBeTruthy();
    expect(isRead('app6')).toBe(true);
    expect(isRead('app4')).toBe(false);
  });

  it('TodayView focuses an adoption story', async () => {
    vi.spyOn(Element.prototype, 'scrollIntoView').mockImplementation(() => {});
    serve(all());
    const { container } = render(TodayView, { focusId: 'st1' });
    await ready(container);
    await waitFor(() => expect(isRead('st1')).toBe(true));
    expect(el(container, 'st1').querySelector('.more')?.classList.contains('clipped')).toBe(false);
    expect(screen.queryByRole('button', { name: '이어서 보기' })).toBeNull();
  });
});
