import { describe, expect, it } from 'vitest';
import { createMatcher, lookup, markTexts, segment, type GlossaryEntry, type Piece } from '../src/lib/glossary';
import sample from './fixtures/glossary.sample.json';

const M = createMatcher(sample as GlossaryEntry[]);

/** 밑줄이 그어진 부분만 [보인 글, 용어] 쌍으로 */
const hits = (pieces: Piece[]) => pieces.filter((p) => p.term).map((p) => [p.text, p.term]);
const one = (text: string) => hits(segment(text, new Set(), M));

describe('glossary matcher', () => {
  it('keeps the whole text in order', () => {
    const pieces = segment('뤼튼이 시리즈 B 투자를 받았다.', new Set(), M);
    expect(pieces.map((p) => p.text).join('')).toBe('뤼튼이 시리즈 B 투자를 받았다.');
  });

  it('prefers the longest term', () => {
    expect(one('AI 에이전트가 일을 한다')).toEqual([['AI 에이전트', 'AI 에이전트']]);
    expect(one('AI로 바꾼다')).toEqual([['AI', 'AI']]);
  });

  it('matches aliases and maps them to the main term', () => {
    expect(one('월간 활성 이용자가 늘었다')).toEqual([['월간 활성 이용자', 'MAU']]);
    expect(one('에이전트를 붙였다')).toEqual([['에이전트', 'AI 에이전트']]);
  });

  it('needs English word boundaries', () => {
    expect(one('RAPID 개발과 APIs')).toEqual([]);
    expect(one('OpenAI의 새 모델')).toEqual([]);
    expect(one('결제 API를 연다')).toEqual([['API', 'API']]);
    expect(one('(RAG) 구조')).toEqual([['RAG', 'RAG']]);
  });

  it('is case-insensitive for English', () => {
    expect(one('mau가 줄었다')).toEqual([['mau', 'MAU']]);
  });

  it('starts Korean terms only after a non-syllable, but allows particles after', () => {
    expect(one('고리텐션 전략')).toEqual([]);
    expect(one('리텐션이 떨어졌다')).toEqual([['리텐션', '리텐션']]);
    expect(one('"리텐션"을 본다')).toEqual([['리텐션', '리텐션']]);
  });

  it('mixed Korean+English term checks the English end boundary', () => {
    expect(one('시리즈 B로 키운다')).toEqual([['시리즈 B', '시리즈 B']]);
    expect(one('시리즈 BX 제품')).toEqual([]);
  });

  it('underlines only the first occurrence per card across all texts', () => {
    const [a, b] = markTexts(['MAU와 MAU', '리텐션과 MAU, 리텐션'], M);
    expect(hits(a)).toEqual([['MAU', 'MAU']]);
    expect(hits(b)).toEqual([['리텐션', '리텐션']]);
  });

  it('a used long term does not let a shorter term match inside it', () => {
    const [a, b] = markTexts(['AI 에이전트', 'AI 에이전트와 AI'], M);
    expect(hits(a)).toEqual([['AI 에이전트', 'AI 에이전트']]);
    expect(hits(b)).toEqual([['AI', 'AI']]);
  });

  it('marks are stable when computed again (no shared state between calls)', () => {
    expect(hits(markTexts(['MAU'], M)[0])).toEqual([['MAU', 'MAU']]);
    expect(hits(markTexts(['MAU'], M)[0])).toEqual([['MAU', 'MAU']]);
  });

  it('ambiguous everyday words need a context cue in the same text', () => {
    expect(one('리만 가설을 반증했다')).toEqual([]);
    expect(one('가설을 세우고 실험으로 검증한다')).toEqual([['가설', '가설']]);
    expect(one('가설 검증부터')).toEqual([['가설 검증', '가설']]);
    expect(one('코인 토큰 발행')).toEqual([]);
    expect(one('LLM 토큰 비용')).toEqual([['토큰', '토큰']]);
    expect(one('회고록을 냈다')).toEqual([]);
    expect(one('스프린트 회고를 했다')).toEqual([['회고', '회고']]);
  });

  it('looks up by term or alias', () => {
    expect(lookup('검색 증강 생성', sample as GlossaryEntry[])?.term).toBe('RAG');
    expect(lookup('rag', sample as GlossaryEntry[])?.term).toBe('RAG');
    expect(lookup('없는 용어', sample as GlossaryEntry[])).toBeUndefined();
  });
});
