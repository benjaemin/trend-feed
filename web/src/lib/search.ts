// 보관함 검색. 서버 없이 index.json 전체를 폰에서 거른다.
import type { IndexEntry, SectionId } from './types';

export interface Filters {
  section?: SectionId;
  tag?: string;
}

/** 검색어를 소문자 단어 목록으로. */
export const words = (q: string): string[] => q.toLowerCase().split(/\s+/).filter(Boolean);

/** 공백으로 나눈 단어가 모두(AND) title·tags·text·source 안에 있는 항목, 날짜 최신순. */
export function search(index: IndexEntry[], q: string, filters: Filters = {}): IndexEntry[] {
  const ws = words(q);
  const tag = filters.tag?.toLowerCase();
  return index
    .filter((e) => {
      if (filters.section && e.section !== filters.section) return false;
      if (tag && !(e.tags ?? []).some((t) => t.toLowerCase() === tag)) return false;
      if (!ws.length) return true;
      const hay = [e.title, ...(e.tags ?? []), e.text, e.source].join(' ').toLowerCase();
      return ws.every((w) => hay.includes(w));
    })
    .sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0)); // 안정 정렬: 같은 날은 원래 순서
}

/** 많이 쓰인 태그 n개(같으면 먼저 나온 순). 대소문자는 구분하되 같은 글자는 합친다. */
export function topTags(index: IndexEntry[], n = 12): string[] {
  const count = new Map<string, number>();
  for (const e of index) for (const t of e.tags ?? []) if (t.trim()) count.set(t, (count.get(t) ?? 0) + 1);
  return [...count.entries()].sort((a, b) => b[1] - a[1]).slice(0, n).map(([t]) => t);
}

export interface Segment {
  text: string;
  hit: boolean;
}

/** 제목을 검색 단어가 맞은 부분과 아닌 부분으로 나눈다. {@html} 없이 <mark>를 그리려는 용도. */
export function highlight(text: string, ws: string[]): Segment[] {
  if (!ws.length) return [{ text, hit: false }];
  const lower = text.toLowerCase();
  const hit = new Array<boolean>(text.length).fill(false);
  for (const w of ws) {
    for (let i = lower.indexOf(w); i >= 0; i = lower.indexOf(w, i + 1)) hit.fill(true, i, i + w.length);
  }
  const out: Segment[] = [];
  for (let i = 0; i < text.length; i++) {
    const last = out[out.length - 1];
    if (last && last.hit === hit[i]) last.text += text[i];
    else out.push({ text: text[i], hit: hit[i] });
  }
  return out.length ? out : [{ text, hit: false }];
}
