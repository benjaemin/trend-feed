import { get } from 'svelte/store';
import { beforeEach, describe, expect, it } from 'vitest';
import {
  isRead,
  isSaved,
  markRead,
  markReadingRead,
  markTermSeen,
  readIds,
  readReadings,
  reloadStore,
  seenTerms,
  toggleReadingRead,
  savedCards,
  savedIds,
  toggleSaved,
} from '../src/lib/store';
import type { Card } from '../src/lib/types';

function card(id: string, title = `제목 ${id}`): Card {
  return {
    id,
    section: 'ai',
    title,
    url: `https://example.com/${id}`,
    source: '출처',
    published: '2026-12-06T09:00:00+09:00',
    image: null,
    tags: [],
  };
}

beforeEach(() => {
  localStorage.clear();
  reloadStore();
});

describe('store', () => {
  it('store toggles saved and persists', () => {
    const c = card('a1');
    expect(isSaved('a1')).toBe(false);

    expect(toggleSaved(c)).toBe(true);
    expect(isSaved('a1')).toBe(true);
    expect(get(savedIds).has('a1')).toBe(true);
    // 카드 전체를 저장해서 오프라인 저장 탭에서도 보이게 한다.
    expect(JSON.parse(localStorage.getItem('tf:saved')!)).toEqual([c]);

    reloadStore(); // 앱을 다시 연 것과 같다
    expect(isSaved('a1')).toBe(true);
    expect(savedCards()).toEqual([c]);

    expect(toggleSaved(c)).toBe(false);
    expect(isSaved('a1')).toBe(false);
    expect(get(savedIds).has('a1')).toBe(false);
    expect(JSON.parse(localStorage.getItem('tf:saved')!)).toEqual([]);
  });

  it('savedCards lists newest first', () => {
    toggleSaved(card('a1'));
    toggleSaved(card('b2'));
    toggleSaved(card('c3'));
    expect(savedCards().map((c) => c.id)).toEqual(['c3', 'b2', 'a1']);
  });

  it('markRead persists and is idempotent', () => {
    expect(isRead('x')).toBe(false);
    markRead('x');
    markRead('x');
    expect(isRead('x')).toBe(true);
    expect(get(readIds)).toEqual(new Set(['x']));
    expect(JSON.parse(localStorage.getItem('tf:read')!)).toEqual(['x']);
    reloadStore();
    expect(isRead('x')).toBe(true);
  });

  it('resets corrupt localStorage', () => {
    localStorage.setItem('tf:read', '{not json');
    localStorage.setItem('tf:saved', '{"id": "not an array"}');
    reloadStore();
    expect(get(readIds).size).toBe(0);
    expect(savedCards()).toEqual([]);
    expect(localStorage.getItem('tf:read')).toBeNull();
    expect(localStorage.getItem('tf:saved')).toBeNull();
    // 다시 쓰면 정상 동작한다.
    markRead('y');
    expect(isRead('y')).toBe(true);
  });

  it('drops malformed entries inside arrays', () => {
    localStorage.setItem('tf:read', JSON.stringify(['ok', 3, null]));
    localStorage.setItem('tf:saved', JSON.stringify([card('s1'), { title: 'id 없음' }, 'x']));
    reloadStore();
    expect([...get(readIds)]).toEqual(['ok']);
    expect(savedCards().map((c) => c.id)).toEqual(['s1']);
  });
});

describe('learning records', () => {
  const reading = (id: string, over: Partial<Card> = {}): Card => ({
    ...card(id, `읽을거리 ${id}`),
    section: 'reading',
    kind: 'basic',
    track: '기획',
    topic: 'PRD 작성법·구성요소',
    ...over,
  });

  it('records a term once with the first date', () => {
    markTermSeen('MAU', '2026-12-06');
    markTermSeen('MAU', '2026-12-07');
    markTermSeen('RAG', '2026-12-07');
    expect(get(seenTerms)).toEqual({ MAU: '2026-12-06', RAG: '2026-12-07' });
    reloadStore();
    expect(get(seenTerms)).toEqual({ MAU: '2026-12-06', RAG: '2026-12-07' });
  });

  it('toggles a reading as read and keeps enough card info to list it', () => {
    expect(toggleReadingRead(reading('b1'), '2026-12-07')).toBe(true);
    const rec = get(readReadings).b1;
    expect(rec).toEqual({
      id: 'b1',
      date: '2026-12-07',
      title: '읽을거리 b1',
      url: 'https://example.com/b1',
      source: '출처',
      kind: 'basic',
      track: '기획',
      topic: 'PRD 작성법·구성요소',
    });
    reloadStore();
    expect(get(readReadings).b1?.title).toBe('읽을거리 b1');
    expect(toggleReadingRead(reading('b1'))).toBe(false);
    expect(get(readReadings).b1).toBeUndefined();
  });

  it('markReadingRead does not unmark and keeps the first date', () => {
    markReadingRead(reading('f1', { kind: 'fresh' }), '2026-12-06');
    markReadingRead(reading('f1', { kind: 'fresh' }), '2026-12-07');
    expect(get(readReadings).f1?.date).toBe('2026-12-06');
  });

  it('drops broken records', () => {
    localStorage.setItem('tf:terms', '{"MAU": 3, "RAG": "2026-12-07"}');
    localStorage.setItem('tf:readings', '[1,2]');
    reloadStore();
    expect(get(seenTerms)).toEqual({ RAG: '2026-12-07' });
    expect(get(readReadings)).toEqual({});
  });
});
