import type { DailyFeed, IndexEntry } from './types';

/** dates.json이 비어 있을 때. 화면에서 "아직 피드가 없어요"로 안내한다. */
export class NoFeedError extends Error {
  constructor() {
    super('발행된 피드가 없습니다');
    this.name = 'NoFeedError';
  }
}

/** 응답 코드가 200대가 아닐 때. */
export class FetchError extends Error {
  constructor(public readonly url: string, public readonly status: number) {
    super(`불러오기 실패 ${status}: ${url}`);
    this.name = 'FetchError';
  }
}

const base = () => import.meta.env.BASE_URL + 'data/';

async function getJson<T>(name: string, init?: RequestInit): Promise<T> {
  const url = base() + name;
  const res = await fetch(url, init);
  if (!res.ok) throw new FetchError(url, res.status);
  // dev·preview의 SPA 대체 응답은 없는 파일에도 index.html을 200으로 준다. JSON이 아니면 "없는 파일"로 본다.
  if (/text\/html/i.test(res.headers.get('content-type') ?? '')) throw new FetchError(url, 404);
  try {
    return (await res.json()) as T;
  } catch {
    throw new FetchError(url, 404);
  }
}

/** 발행된 날짜 목록, 최신순. 매일 바뀌므로 캐시를 다시 확인한다. */
export function loadDates(): Promise<string[]> {
  return getJson<string[]>('dates.json', { cache: 'no-cache' });
}

export function loadFeed(date: string): Promise<DailyFeed> {
  return getJson<DailyFeed>(`${date}.json`);
}

export function loadIndex(): Promise<IndexEntry[]> {
  return getJson<IndexEntry[]>('index.json', { cache: 'no-cache' });
}

/** 오늘 피드가 있으면 오늘, 없으면 가장 최근 피드. */
export async function loadLatestFeed(today: string): Promise<{ feed: DailyFeed; isToday: boolean }> {
  const dates = [...(await loadDates())].sort().reverse();
  if (dates.length === 0) throw new NoFeedError();
  const isToday = dates.includes(today);
  const feed = await loadFeed(isToday ? today : dates[0]);
  return { feed, isToday };
}
