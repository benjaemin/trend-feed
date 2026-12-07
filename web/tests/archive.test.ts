import { fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { reloadStore, toggleSaved } from '../src/lib/store';
import type { Card, IndexEntry } from '../src/lib/types';
import ArchiveView from '../src/views/ArchiveView.svelte';
import SavedView from '../src/views/SavedView.svelte';

const idx: IndexEntry[] = [
  { id: 'a1', date: '2026-12-06', section: 'ai', title: '토스 AI 상담 출시', source: '토스 테크', tags: ['금융'], text: '' },
  { id: 'a2', date: '2026-12-06', section: 'pm', title: '기획자가 쓰는 프롬프트', source: 'Lenny', tags: [], text: '' },
  { id: 'b1', date: '2026-12-05', section: 'ai', title: 'Gemini 새 모델', source: 'Google', tags: [], text: '' },
];

function serve(index: IndexEntry[] | 'fail') {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith('index.json') && index !== 'fail') return new Response(JSON.stringify(index), { status: 200 });
      return new Response('x', { status: 500 });
    }),
  );
}

beforeEach(() => {
  localStorage.clear();
  reloadStore();
});
afterEach(() => vi.unstubAllGlobals());

describe('ArchiveView', () => {
  it('ArchiveView groups by date and links to day route', async () => {
    serve(idx);
    render(ArchiveView);
    const rows = await screen.findAllByRole('link', { name: /카드 \d+개/ });
    expect(rows).toHaveLength(2);
    expect(rows[0].getAttribute('href')).toBe('#/day/2026-12-06');
    expect(rows[0].textContent).toContain('12/6 (일)');
    expect(rows[0].textContent).toContain('카드 2개');
    expect(rows[1].getAttribute('href')).toBe('#/day/2026-12-05');
  });

  it('search shows results linking to the card, with marked words', async () => {
    serve(idx);
    const { container } = render(ArchiveView);
    const input = await screen.findByRole('searchbox');
    await fireEvent.input(input, { target: { value: '토스 ai' } });
    await screen.findByText('검색 결과 1개'); // 디바운스 뒤
    const link = screen.getByRole('link', { name: /토스 AI 상담 출시/ });
    expect(link.getAttribute('href')).toBe('#/day/2026-12-06?card=a1');
    expect(container.querySelectorAll('mark').length).toBe(2);
    expect(screen.getByText('검색 결과 1개')).toBeTruthy();
  });

  it('shows empty state when nothing matches', async () => {
    serve(idx);
    render(ArchiveView);
    await fireEvent.input(await screen.findByRole('searchbox'), { target: { value: '없는말' } });
    expect(await screen.findByText('검색 결과가 없어요')).toBeTruthy();
  });

  it('section chip filters and toggles off', async () => {
    serve(idx);
    render(ArchiveView);
    await screen.findByRole('searchbox');
    await fireEvent.click(screen.getByRole('button', { name: 'PM 실무' }));
    expect(await screen.findByRole('link', { name: /기획자가 쓰는 프롬프트/ })).toBeTruthy();
    expect(screen.queryByRole('link', { name: /토스 AI/ })).toBeNull();
    await fireEvent.click(screen.getByRole('button', { name: '전체' }));
    expect(await screen.findAllByRole('link', { name: /카드 \d+개/ })).toHaveLength(2);
  });

  it('tag chip selects and deselects', async () => {
    serve(idx);
    render(ArchiveView);
    const chip = await screen.findByRole('button', { name: '#금융' });
    await fireEvent.click(chip);
    expect(chip.getAttribute('aria-pressed')).toBe('true');
    expect(await screen.findByText('검색 결과 1개')).toBeTruthy();
    await fireEvent.click(chip);
    expect(chip.getAttribute('aria-pressed')).toBe('false');
    expect(screen.queryByText('검색 결과 1개')).toBeNull();
  });

  it('retries after an error', async () => {
    serve('fail');
    render(ArchiveView);
    const retry = await screen.findByRole('button', { name: '다시 시도' });
    serve(idx);
    await fireEvent.click(retry);
    await waitFor(() => expect(screen.getAllByRole('link', { name: /카드 \d+개/ })).toHaveLength(2));
  });
});

const card = (id: string, over: Partial<Card> = {}): Card => ({
  id,
  section: 'ai',
  title: `저장 카드 ${id}`,
  url: `https://example.com/${id}`,
  source: '출처',
  published: null,
  image: null,
  tags: [],
  ...over,
});

describe('SavedView', () => {
  it('SavedView updates when a card is unsaved', async () => {
    serve(idx);
    toggleSaved(card('a1', { title: '토스 AI 상담 출시' }));
    toggleSaved(card('zz'));
    render(SavedView);
    expect(screen.getByText('토스 AI 상담 출시')).toBeTruthy();
    expect(screen.getByText('저장 카드 zz')).toBeTruthy();
    // 최신 저장이 위
    const titles = screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent);
    expect(titles).toEqual(['저장 카드 zz', '토스 AI 상담 출시']);
    await fireEvent.click(screen.getByRole('button', { name: '저장 카드 zz 저장' }));
    expect(screen.queryByText('저장 카드 zz')).toBeNull();
    await fireEvent.click(screen.getByRole('button', { name: '토스 AI 상담 출시 저장' }));
    expect(await screen.findByText('저장한 카드가 없어요')).toBeTruthy();
    expect(screen.getByText('카드의 북마크를 누르면 여기에 모여요')).toBeTruthy();
  });

  it('links to the day feed when the index knows the card, else the original url', async () => {
    serve(idx);
    toggleSaved(card('a1', { title: '토스 AI 상담 출시' }));
    toggleSaved(card('zz'));
    render(SavedView);
    await waitFor(() =>
      expect(screen.getByText('토스 AI 상담 출시').closest('a')?.getAttribute('href')).toBe('#/day/2026-12-06?card=a1'),
    );
    const out = screen.getByText('저장 카드 zz').closest('a')!;
    expect(out.getAttribute('href')).toBe('https://example.com/zz');
    expect(out.getAttribute('target')).toBe('_blank');
  });
});
