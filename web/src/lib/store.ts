// 읽음·저장 기록. 폰 안(localStorage)에만 남기고 서버로 보내지 않는다(설계 4.3).
import { get, writable } from 'svelte/store';
import { todayKst } from './format';
import type { Card } from './types';

const READ_KEY = 'tf:read'; // string[] (카드 id)
const SAVED_KEY = 'tf:saved'; // Card[], 최근 저장이 앞
const TERMS_KEY = 'tf:terms'; // { 용어: 처음 연 날짜 } (넣은 순서 = 만난 순서)
const READINGS_KEY = 'tf:readings'; // { 읽을거리 id: ReadingRecord }

/** 읽은 읽을거리. 공부 탭에서 목록과 '거친 주제'를 보여 줄 만큼 카드 정보를 함께 남긴다. */
export interface ReadingRecord {
  id: string;
  date: string; // 읽음으로 한 날(KST)
  title: string;
  url: string;
  source: string;
  kind?: string;
  track?: string;
  topic?: string;
}

const isCard = (v: unknown): v is Card =>
  !!v && typeof v === 'object' && typeof (v as Card).id === 'string' && typeof (v as Card).title === 'string';

/** 깨진 JSON이나 배열이 아닌 값은 지우고 빈 배열로 시작한다. 배열 안 잘못된 항목은 버린다. */
function readList<T>(key: string, ok: (v: unknown) => v is T): T[] {
  try {
    const raw = localStorage.getItem(key);
    if (raw == null) return [];
    const val: unknown = JSON.parse(raw);
    if (!Array.isArray(val)) throw new Error('not an array');
    return val.filter(ok);
  } catch {
    try {
      localStorage.removeItem(key);
    } catch {
      /* 저장소를 못 쓰는 환경(사파리 개인 정보 보호 등) */
    }
    return [];
  }
}

function writeList(key: string, list: unknown) {
  try {
    localStorage.setItem(key, JSON.stringify(list));
  } catch {
    /* 용량 초과 등. 화면 상태는 메모리에서 계속 유지된다. */
  }
}

/** 깨진 JSON이나 객체가 아닌 값은 지우고 빈 객체로 시작한다. 잘못된 값은 버린다. */
function readMap<T>(key: string, ok: (v: unknown) => v is T): Record<string, T> {
  try {
    const raw = localStorage.getItem(key);
    if (raw == null) return {};
    const val: unknown = JSON.parse(raw);
    if (!val || typeof val !== 'object' || Array.isArray(val)) throw new Error('not an object');
    return Object.fromEntries(Object.entries(val).filter(([, v]) => ok(v))) as Record<string, T>;
  } catch {
    try {
      localStorage.removeItem(key);
    } catch {
      /* 저장소를 못 쓰는 환경 */
    }
    return {};
  }
}

const isDate = (v: unknown): v is string => typeof v === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(v);
const isRecord = (v: unknown): v is ReadingRecord =>
  !!v &&
  typeof v === 'object' &&
  typeof (v as ReadingRecord).id === 'string' &&
  typeof (v as ReadingRecord).title === 'string' &&
  isDate((v as ReadingRecord).date);

let saved: Card[] = [];

export const readIds = writable<Set<string>>(new Set());
export const savedIds = writable<Set<string>>(new Set());
/** 만난 용어(시트를 연 용어) -> 처음 연 날짜 */
export const seenTerms = writable<Record<string, string>>({});
/** 읽은 읽을거리 id -> 기록 */
export const readReadings = writable<Record<string, ReadingRecord>>({});

/** localStorage에서 다시 읽는다. 시작할 때와 다른 탭에서 바꿨을 때 부른다. */
export function reloadStore() {
  readIds.set(new Set(readList(READ_KEY, (v): v is string => typeof v === 'string')));
  saved = readList(SAVED_KEY, isCard);
  savedIds.set(new Set(saved.map((c) => c.id)));
  seenTerms.set(readMap(TERMS_KEY, isDate));
  readReadings.set(readMap(READINGS_KEY, isRecord));
}

export const isRead = (id: string) => get(readIds).has(id);

export function markRead(id: string) {
  const cur = get(readIds);
  if (cur.has(id)) return;
  const next = new Set(cur).add(id);
  readIds.set(next);
  writeList(READ_KEY, [...next]);
}

export const isSaved = (id: string) => get(savedIds).has(id);

/** 저장돼 있으면 빼고, 아니면 맨 앞에 넣는다. 저장 뒤 상태를 돌려준다. */
export function toggleSaved(card: Card): boolean {
  const on = !isSaved(card.id);
  saved = on ? [card, ...saved] : saved.filter((c) => c.id !== card.id);
  writeList(SAVED_KEY, saved);
  savedIds.set(new Set(saved.map((c) => c.id)));
  return on;
}

export const savedCards = (): Card[] => [...saved];

/** 용어 시트를 열면 부른다. 처음 연 날짜만 남긴다. */
export function markTermSeen(term: string, date: string = todayKst()) {
  const cur = get(seenTerms);
  if (!term || term in cur) return;
  const next = { ...cur, [term]: date };
  seenTerms.set(next);
  writeList(TERMS_KEY, next);
}

const recordOf = (c: Card, date: string): ReadingRecord => ({
  id: c.id,
  date,
  title: c.title,
  url: c.url,
  source: c.source,
  ...(c.kind ? { kind: c.kind } : {}),
  ...(c.track ? { track: c.track } : {}),
  ...(c.topic ? { topic: c.topic } : {}),
});

function setReadings(next: Record<string, ReadingRecord>) {
  readReadings.set(next);
  writeList(READINGS_KEY, next);
}

/** "다 읽었어요": 읽음이면 풀고, 아니면 읽음으로. 바뀐 뒤 상태를 돌려준다. */
export function toggleReadingRead(card: Card, date: string = todayKst()): boolean {
  const cur = get(readReadings);
  if (cur[card.id]) {
    const { [card.id]: _, ...rest } = cur;
    setReadings(rest);
    return false;
  }
  setReadings({ ...cur, [card.id]: recordOf(card, date) });
  return true;
}

/** 새 읽을거리 링크를 누르면 읽음으로(풀지 않는다). */
export function markReadingRead(card: Card, date: string = todayKst()) {
  const cur = get(readReadings);
  if (cur[card.id]) return;
  setReadings({ ...cur, [card.id]: recordOf(card, date) });
}

reloadStore();

if (typeof window !== 'undefined') {
  window.addEventListener('storage', (e) => {
    if (e.key === null || [READ_KEY, SAVED_KEY, TERMS_KEY, READINGS_KEY].includes(e.key)) reloadStore();
  });
}
