import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { FetchError, loadDates, loadFeed, loadIndex, loadLatestFeed, NoFeedError } from '../src/lib/api';
import { dayLabel, koDate, relTime, todayKst } from '../src/lib/format';
import type { DailyFeed } from '../src/lib/types';

function feed(date: string): DailyFeed {
  return { date, generated_at: `${date}T00:00:00Z`, try_today: null, sections: [] };
}

/** 경로 끝 파일 이름 → 응답 본문. 없는 파일은 404. */
function fakeFetch(files: Record<string, unknown>) {
  const fn = vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    const name = url.slice(url.lastIndexOf('/') + 1);
    if (!(name in files)) return new Response('not found', { status: 404 });
    return new Response(JSON.stringify(files[name]), { status: 200 });
  });
  vi.stubGlobal('fetch', fn);
  return fn;
}

afterEach(() => vi.unstubAllGlobals());

describe('api', () => {
  it('loadLatestFeed falls back to latest date', async () => {
    fakeFetch({ 'dates.json': ['2026-12-06'], '2026-12-06.json': feed('2026-12-06') });
    const r = await loadLatestFeed('2026-12-07');
    expect(r.isToday).toBe(false);
    expect(r.feed.date).toBe('2026-12-06');
  });

  it('loadLatestFeed uses today when available', async () => {
    fakeFetch({
      'dates.json': ['2026-12-07', '2026-12-06'],
      '2026-12-07.json': feed('2026-12-07'),
      '2026-12-06.json': feed('2026-12-06'),
    });
    const r = await loadLatestFeed('2026-12-07');
    expect(r.isToday).toBe(true);
    expect(r.feed.date).toBe('2026-12-07');
  });

  it('loadLatestFeed throws NoFeedError when dates is empty', async () => {
    fakeFetch({ 'dates.json': [] });
    await expect(loadLatestFeed('2026-12-07')).rejects.toBeInstanceOf(NoFeedError);
  });

  it('fetch errors throw', async () => {
    fakeFetch({});
    await expect(loadDates()).rejects.toThrow(/404/);
    await expect(loadFeed('2026-12-01')).rejects.toMatchObject({ status: 404 });
    await expect(loadFeed('2026-12-01')).rejects.toBeInstanceOf(FetchError);
  });

  it('network failure throws', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('Failed to fetch'); }));
    await expect(loadIndex()).rejects.toThrow();
  });

  it('requests files under BASE_URL + data/', async () => {
    const fn = fakeFetch({ 'index.json': [] });
    await loadIndex();
    expect(String(fn.mock.calls[0][0])).toBe(import.meta.env.BASE_URL + 'data/index.json');
  });
});

describe('format', () => {
  it('dayLabel says 오늘, 어제, or M/D', () => {
    expect(dayLabel('2026-12-07', '2026-12-07')).toBe('오늘');
    expect(dayLabel('2026-12-06', '2026-12-07')).toBe('어제');
    expect(dayLabel('2026-11-30', '2026-12-01')).toBe('어제');
    expect(dayLabel('2026-12-05', '2026-12-07')).toBe('12/5');
  });

  it('koDate formats weekday', () => {
    expect(koDate('2026-12-07')).toBe('12/7 (월)');
    expect(koDate('2026-12-06')).toBe('12/6 (일)');
    expect(koDate('2027-01-01')).toBe('1/1 (금)');
  });

  describe('relTime', () => {
    const now = new Date('2026-12-07T12:00:00Z');

    it('relTime hours', () => {
      expect(relTime('2026-12-07T09:00:00Z', now)).toBe('3시간 전');
      expect(relTime('2026-12-07T18:00:00+09:00', now)).toBe('3시간 전');
    });

    it('relTime minutes and just now', () => {
      expect(relTime('2026-12-07T11:59:30Z', now)).toBe('방금');
      expect(relTime('2026-12-07T11:15:00Z', now)).toBe('45분 전');
      expect(relTime('2026-12-07T12:30:00Z', now)).toBe('방금'); // 미래 시각
    });

    it('relTime days then date', () => {
      expect(relTime('2026-12-05T12:00:00Z', now)).toBe('2일 전');
      expect(relTime('2026-11-20T12:00:00Z', now)).toBe('11/20');
    });

    it('relTime empty for null or invalid', () => {
      expect(relTime(null, now)).toBe('');
      expect(relTime('not a date', now)).toBe('');
    });
  });

  it('todayKst uses Korea time', () => {
    expect(todayKst(new Date('2026-12-06T14:59:00Z'))).toBe('2026-12-06');
    expect(todayKst(new Date('2026-12-06T15:00:00Z'))).toBe('2026-12-07');
  });
});

describe('api spa fallback', () => {
  it('maps an html 200 response (SPA fallback) to FetchError 404', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response('<!doctype html><html></html>', { status: 200, headers: { 'content-type': 'text/html' } })),
    );
    await expect(loadFeed('2020-01-01')).rejects.toMatchObject({ name: 'FetchError', status: 404 });
  });

  it('maps unparsable json to FetchError 404', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response('<html>', { status: 200 })));
    await expect(loadFeed('2020-01-01')).rejects.toBeInstanceOf(FetchError);
  });
});
