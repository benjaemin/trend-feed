import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { get } from 'svelte/store';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import NewsCard from '../src/components/NewsCard.svelte';
import PersonPost from '../src/components/PersonPost.svelte';
import ReadingCard from '../src/components/ReadingCard.svelte';
import StoryCard from '../src/components/StoryCard.svelte';
import TermSheet from '../src/components/TermSheet.svelte';
import { setGlossary, type GlossaryEntry } from '../src/lib/glossary';
import { closeTerm, openTerm, sheetTerm } from '../src/lib/sheet';
import { readReadings, reloadStore, seenTerms } from '../src/lib/store';
import type { Card, DailyFeed } from '../src/lib/types';
import StudyView from '../src/views/StudyView.svelte';
import TodayView from '../src/views/TodayView.svelte';
import sample from './fixtures/glossary.sample.json';

const basic: Card = {
  id: 'b-p-1',
  section: 'reading',
  title: '모두가 알지만 누구도 제대로 쓰지 못하는, PRD',
  url: 'https://yozm.example/prd',
  source: '요즘IT',
  published: '2024-11',
  image: null,
  tags: [],
  kind: 'basic',
  track: '기획',
  topic: 'PRD 작성법·구성요소',
  topic_no: 2,
  topic_total: 15,
  learn: 'PRD가 실패하는 이유와 제대로 쓰는 방법',
};

const fresh: Card = {
  id: 'f1',
  section: 'reading',
  title: 'RAG 입문 가이드',
  url: 'https://toss.example/rag',
  source: '토스 테크',
  published: '2026-12-06T09:00:00+09:00',
  image: null,
  tags: [],
  kind: 'fresh',
  track: 'AI',
  topic: 'RAG: 임베딩, 벡터DB, 청킹, 리랭킹',
};

function news(id: string, over: Partial<Card> = {}): Card {
  return {
    id,
    section: 'ai',
    title: `카드 ${id}`,
    url: `https://example.com/${id}`,
    source: '출처',
    published: '2026-12-06T09:00:00+09:00',
    image: null,
    tags: [],
    ...over,
  };
}

beforeEach(() => {
  localStorage.clear();
  reloadStore();
  setGlossary(sample as GlossaryEntry[]);
  closeTerm();
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('ReadingCard', () => {
  it('shows the basic reading with learn box, buttons and progress', () => {
    render(ReadingCard, { cards: [basic, fresh] });
    expect(screen.getByText('오늘의 읽을거리')).toBeTruthy();
    expect(screen.getByRole('heading', { name: basic.title })).toBeTruthy();
    expect(screen.getByText('이 글에서 알게 되는 것')).toBeTruthy();
    expect(screen.getByText(basic.learn!)).toBeTruthy();
    const go = screen.getByRole('link', { name: '읽으러 가기' });
    expect(go.getAttribute('href')).toBe(basic.url);
    expect(go.getAttribute('target')).toBe('_blank');
    expect(screen.getByText('기획 기초 2/15 주제')).toBeTruthy();
  });

  it('"다 읽었어요" toggles the read record', async () => {
    render(ReadingCard, { cards: [basic] });
    const done = screen.getByRole('button', { name: '다 읽었어요' });
    expect(done.getAttribute('aria-pressed')).toBe('false');
    await fireEvent.click(done);
    expect(get(readReadings)['b-p-1']).toMatchObject({ title: basic.title, track: '기획', kind: 'basic' });
    expect(done.getAttribute('aria-pressed')).toBe('true');
    expect(done.textContent).toContain('읽었어요');
    await fireEvent.click(done);
    expect(get(readReadings)['b-p-1']).toBeUndefined();
  });

  it('fresh reading is a link that marks it read', async () => {
    render(ReadingCard, { cards: [basic, fresh] });
    const link = screen.getByRole('link', { name: /RAG 입문 가이드/ });
    expect(link.getAttribute('href')).toBe(fresh.url);
    expect(link.textContent).toContain('새로 나온 읽을거리');
    expect(link.textContent).toContain('주제: RAG');
    link.addEventListener('click', (e) => e.preventDefault());
    await fireEvent.click(link);
    expect(get(readReadings).f1).toMatchObject({ kind: 'fresh', track: 'AI' });
  });

  it('shows only the fresh block when the basic list is used up', () => {
    render(ReadingCard, { cards: [fresh] });
    expect(screen.queryByRole('button', { name: '다 읽었어요' })).toBeNull();
    expect(screen.getByRole('link', { name: /RAG 입문 가이드/ })).toBeTruthy();
  });
});

describe('TermSheet', () => {
  it('opening a term shows the sheet and records it as seen', async () => {
    render(TermSheet);
    openTerm('MAU');
    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getByRole('heading', { name: 'MAU' })).toBeTruthy();
    expect(within(dialog).getByText('지표')).toBeTruthy();
    expect(within(dialog).getByText('한 달 동안 한 번이라도 쓴 사람 수야.')).toBeTruthy();
    expect(within(dialog).getByText('회의에서 이렇게 써')).toBeTruthy();
    expect(Object.keys(get(seenTerms))).toEqual(['MAU']);
  });

  it('shows parts and switches term from a related chip', async () => {
    render(TermSheet);
    openTerm('시리즈 B');
    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getByText('투자 단계 흐름')).toBeTruthy();
    await fireEvent.click(within(dialog).getByRole('button', { name: '리텐션' }));
    expect(within(screen.getByRole('dialog')).getByRole('heading', { name: '리텐션' })).toBeTruthy();
    expect(Object.keys(get(seenTerms))).toEqual(['시리즈 B', '리텐션']);
  });

  it('hides related terms that are not in the glossary', async () => {
    render(TermSheet);
    openTerm('PRD');
    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).queryByRole('button', { name: '없는 용어' })).toBeNull();
  });

  it('closes on backdrop tap and Escape', async () => {
    const { container } = render(TermSheet);
    openTerm('MAU');
    await screen.findByRole('dialog');
    await fireEvent.click(container.querySelector('.dim')!);
    expect(get(sheetTerm)).toBeNull();
    openTerm('RAG');
    await screen.findByRole('dialog');
    await fireEvent.keyDown(window, { key: 'Escape' });
    expect(get(sheetTerm)).toBeNull();
  });
});

describe('TermText in cards', () => {
  it('NewsCard underlines the first glossary term in the summary, not in the title', async () => {
    render(NewsCard, {
      card: news('n1', { title: 'MAU 급증한 앱', summary: ['MAU가 늘었다.', '다시 MAU와 리텐션.'] }),
      size: 'row',
    });
    await fireEvent.click(screen.getByRole('button', { name: 'MAU 급증한 앱' }));
    const terms = screen.getAllByRole('button', { name: /^용어 설명:/ });
    expect(terms.map((b) => b.getAttribute('aria-label'))).toEqual(['용어 설명: MAU', '용어 설명: 리텐션']);
    expect(screen.getByRole('heading', { level: 3 }).querySelector('.term')).toBeNull();
    await fireEvent.click(terms[0]);
    expect(get(sheetTerm)).toBe('MAU');
    expect(get(seenTerms).MAU).toBeTruthy();
  });

  it('StoryCard lead and PersonPost points get term buttons', () => {
    render(StoryCard, { card: news('s1', { section: 'adoption', lead: '사내 문서에 RAG를 붙였다.' }) });
    expect(screen.getByRole('button', { name: '용어 설명: RAG' })).toBeTruthy();
    render(PersonPost, { card: news('p1', { section: 'pm', points: ['PRD부터 쓴다', 'API 스펙을 본다'] }) });
    expect(screen.getByRole('button', { name: '용어 설명: PRD' })).toBeTruthy();
    expect(screen.getByRole('button', { name: '용어 설명: API' })).toBeTruthy();
  });
});

describe('StudyView', () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date('2026-12-07T09:00:00+09:00'));
  });

  it('shows empty states when nothing is recorded', async () => {
    render(StudyView);
    expect(screen.getByText('아직 만난 용어가 없어요')).toBeTruthy();
    await fireEvent.click(screen.getByRole('tab', { name: '읽은 글' }));
    expect(screen.getByText('아직 읽은 글이 없어요')).toBeTruthy();
  });

  it('lists seen terms newest first and opens the sheet', async () => {
    localStorage.setItem('tf:terms', JSON.stringify({ MAU: '2026-12-05', RAG: '2026-12-07', 리텐션: '2026-12-07' }));
    reloadStore();
    render(StudyView);
    const stat = screen.getByText('만난 용어', { selector: '.stat span' }).closest('.stat')!;
    expect(stat.textContent).toContain('3');
    const items = screen.getAllByRole('button', { name: /용어 다시 보기/ });
    expect(items.map((b) => b.querySelector('.t')!.textContent)).toEqual(['리텐션', 'RAG', 'MAU']);
    expect(items[0].textContent).toContain('오늘');
    expect(items[2].textContent).toContain('12/5');
    expect(items[1].textContent).toContain('답하기 전에 자료를 찾아 붙이는 방식이야');
    await fireEvent.click(items[1]);
    expect(get(sheetTerm)).toBe('RAG');
  });

  it('lists read readings and marks covered topics', async () => {
    localStorage.setItem(
      'tf:readings',
      JSON.stringify({
        'b-p-1': { id: 'b-p-1', date: '2026-12-06', title: basic.title, url: basic.url, source: '요즘IT', kind: 'basic', track: '기획', topic: 'PRD 작성법·구성요소' },
        f1: { id: 'f1', date: '2026-12-07', title: fresh.title, url: fresh.url, source: '토스 테크', kind: 'fresh', track: 'AI', topic: fresh.topic },
      }),
    );
    reloadStore();
    render(StudyView);
    await fireEvent.click(screen.getByRole('tab', { name: '읽은 글' }));
    const links = screen.getAllByRole('link');
    expect(links.map((a) => a.getAttribute('href'))).toEqual([fresh.url, basic.url]);
    const plan = screen.getByRole('group', { name: '읽은 글로 거친 주제 · 기획' });
    const on = within(plan).getAllByText(/.+/, { selector: '.on' }).map((e) => e.textContent);
    expect(on).toEqual(['PRD']);
    expect(within(plan).getByText('전체 흐름').classList.contains('on')).toBe(false);
    const ai = screen.getByRole('group', { name: '읽은 글로 거친 주제 · AI' });
    expect(within(ai).getByText('RAG').classList.contains('on')).toBe(true);
  });
});

describe('TodayView reading placement', () => {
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

  it('puts the reading card right after the try card with its own nav chip', async () => {
    serve({
      date: '2026-12-06',
      generated_at: '2026-12-06T00:00:00Z',
      try_today: { name: '피클', icon: null, reason: '써 볼 만해요', link: 'https://apps.example/1', card_id: 'a1' },
      sections: [
        { id: 'reading', title: '오늘의 읽을거리', cards: [basic, fresh] },
        { id: 'ai', title: 'AI 트렌드', cards: [news('a1'), news('a2')] },
      ],
    });
    const { container } = render(TodayView, { date: '2026-12-06' });
    await waitFor(() => expect(container.querySelector('[data-ready="true"]')).not.toBeNull());
    const order = Array.from(container.querySelectorAll('.try, #sec-reading, #sec-ai')).map(
      (e) => e.id || 'try',
    );
    expect(order).toEqual(['try', 'sec-reading', 'sec-ai']);
    const nav = screen.getByRole('navigation', { name: '섹션 바로가기' });
    expect(within(nav).getAllByRole('button').map((b) => b.textContent?.trim())).toEqual(['읽을거리', 'AI']);
    expect(screen.getByText('읽음 0/2')).toBeTruthy(); // 읽을거리는 뉴스 읽음 수에 넣지 않는다
  });
});
