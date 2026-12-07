import { describe, expect, it } from 'vitest';
import { highlight, search, topTags } from '../src/lib/search';
import type { IndexEntry } from '../src/lib/types';

function e(id: string, over: Partial<IndexEntry> = {}): IndexEntry {
  return { id, date: '2026-12-06', section: 'ai', title: `제목 ${id}`, source: '출처', tags: [], text: '', ...over };
}

const toss = e('a', { title: '토스 AI 상담', tags: ['금융'], text: '고객 상담을 자동화했다', source: '토스 테크' });
const other = e('b', { date: '2026-12-05', title: 'Gemini 업데이트', tags: ['LLM'], section: 'app_update' });

describe('search', () => {
  it('search matches korean words across fields', () => {
    expect(search([toss, other], '금융 AI', {}).map((x) => x.id)).toEqual(['a']);
    expect(search([toss, other], '  ai   상담 ', {}).map((x) => x.id)).toEqual(['a']);
    expect(search([toss, other], '토스테크', {}).length).toBe(0);
    expect(search([toss, other], '자동화', {}).map((x) => x.id)).toEqual(['a']);
  });

  it('search requires all words', () => {
    expect(search([toss, other], '금융 gemini', {})).toEqual([]);
  });

  it('search filters by section', () => {
    expect(search([toss, other], '', { section: 'app_update' }).map((x) => x.id)).toEqual(['b']);
    expect(search([toss, other], 'ai', { section: 'app_update' })).toEqual([]);
  });

  it('search filters by tag and sorts newest first', () => {
    const older = e('c', { date: '2026-12-01', tags: ['LLM'] });
    expect(search([older, other, toss], '', { tag: 'llm' }).map((x) => x.id)).toEqual(['b', 'c']);
    expect(search([older, toss, other], '', {}).map((x) => x.id)).toEqual(['a', 'b', 'c']);
  });

  it('topTags counts frequency', () => {
    const idx = [e('1', { tags: ['A', 'B'] }), e('2', { tags: ['B'] }), e('3', { tags: ['B', 'C'] }), e('4', { tags: ['A'] })];
    expect(topTags(idx, 2)).toEqual(['B', 'A']);
    expect(topTags([e('x')])).toEqual([]);
  });

  it('highlight splits title into matched segments', () => {
    expect(highlight('토스 AI 상담', ['ai'])).toEqual([
      { text: '토스 ', hit: false },
      { text: 'AI', hit: true },
      { text: ' 상담', hit: false },
    ]);
    expect(highlight('abc', [])).toEqual([{ text: 'abc', hit: false }]);
  });
});
