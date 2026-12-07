import { fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import OfflineBanner from '../src/components/OfflineBanner.svelte';
import PullToRefresh from '../src/components/PullToRefresh.svelte';
import { datesToPrecache, precacheRecent } from '../src/lib/offline';

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function setOnline(v: boolean) {
  Object.defineProperty(navigator, 'onLine', { configurable: true, get: () => v });
}

describe('datesToPrecache', () => {
  it('takes latest 14', () => {
    const dates = Array.from({ length: 20 }, (_, i) => `2026-11-${String(i + 1).padStart(2, '0')}`);
    const r = datesToPrecache(dates);
    expect(r).toHaveLength(14);
    expect(r[0]).toBe('2026-11-20');
    expect(r[13]).toBe('2026-11-07');
  });

  it('does not rely on input order', () => {
    expect(datesToPrecache(['2026-12-01', '2026-12-03', '2026-12-02'], 2)).toEqual(['2026-12-03', '2026-12-02']);
  });
});

describe('precacheRecent', () => {
  it('does nothing offline', async () => {
    setOnline(false);
    const f = vi.fn();
    vi.stubGlobal('fetch', f);
    await precacheRecent();
    expect(f).not.toHaveBeenCalled();
    setOnline(true);
  });

  it('swallows errors', async () => {
    setOnline(true);
    vi.stubGlobal('fetch', vi.fn(async () => { throw new Error('boom'); }));
    await expect(precacheRecent()).resolves.toBeUndefined();
  });

  it('puts index, dates and recent feeds into tf-data', async () => {
    setOnline(true);
    const put = vi.fn(async () => {});
    vi.stubGlobal('caches', { open: async () => ({ put, match: async () => undefined, keys: async () => [], delete: async () => true }) });
    vi.stubGlobal('fetch', vi.fn(async (u: RequestInfo | URL) => {
      const url = String(u);
      if (url.endsWith('dates.json')) return new Response(JSON.stringify(['2026-12-06', '2026-12-05']), { headers: { 'content-type': 'application/json' } });
      return new Response('{}', { headers: { 'content-type': 'application/json' } });
    }));
    await precacheRecent();
    const urls = put.mock.calls.map((c) => String((c as unknown[])[0]));
    expect(urls.some((u) => u.endsWith('/data/dates.json'))).toBe(true);
    expect(urls.some((u) => u.endsWith('/data/index.json'))).toBe(true);
    expect(urls.some((u) => u.endsWith('/data/2026-12-06.json'))).toBe(true);
    expect(urls.some((u) => u.endsWith('/data/2026-12-05.json'))).toBe(true);
  });
});

describe('OfflineBanner', () => {
  it('shows when offline', async () => {
    setOnline(false);
    render(OfflineBanner);
    expect(screen.getByText('오프라인 · 저장된 피드를 보고 있어요')).toBeTruthy();
    setOnline(true);
  });

  it('hidden online, reacts to events', async () => {
    setOnline(true);
    render(OfflineBanner);
    expect(screen.queryByText(/오프라인/)).toBeNull();
    setOnline(false);
    window.dispatchEvent(new Event('offline'));
    await waitFor(() => expect(screen.getByText(/오프라인/)).toBeTruthy());
    setOnline(true);
    window.dispatchEvent(new Event('online'));
    await waitFor(() => expect(screen.queryByText(/오프라인/)).toBeNull());
  });
});

function touch(type: string, y: number) {
  const ev = new Event(type, { bubbles: true, cancelable: true }) as Event & { touches: unknown[]; changedTouches: unknown[] };
  const t = [{ clientX: 100, clientY: y }];
  ev.touches = type === 'touchend' ? [] : t;
  ev.changedTouches = t;
  return ev;
}

describe('PullToRefresh', () => {
  async function pull(el: Element, from: number, to: number) {
    el.dispatchEvent(touch('touchstart', from));
    el.dispatchEvent(touch('touchmove', to));
    el.dispatchEvent(touch('touchend', to));
  }

  it('triggers after threshold', async () => {
    Object.defineProperty(window, 'scrollY', { configurable: true, value: 0 });
    const onrefresh = vi.fn(() => Promise.resolve());
    const { container } = render(PullToRefresh, { onrefresh });
    const host = container.querySelector('[data-ptr]')!;
    await pull(host, 100, 600); // 500px 당김, 감쇠 후에도 70 이상
    await waitFor(() => expect(onrefresh).toHaveBeenCalledTimes(1));
  });

  it('does not trigger below threshold', async () => {
    Object.defineProperty(window, 'scrollY', { configurable: true, value: 0 });
    const onrefresh = vi.fn(() => Promise.resolve());
    const { container } = render(PullToRefresh, { onrefresh });
    await pull(container.querySelector('[data-ptr]')!, 100, 130);
    expect(onrefresh).not.toHaveBeenCalled();
  });

  it('ignores when not at top', async () => {
    Object.defineProperty(window, 'scrollY', { configurable: true, value: 200 });
    const onrefresh = vi.fn(() => Promise.resolve());
    const { container } = render(PullToRefresh, { onrefresh });
    await pull(container.querySelector('[data-ptr]')!, 100, 600);
    expect(onrefresh).not.toHaveBeenCalled();
    Object.defineProperty(window, 'scrollY', { configurable: true, value: 0 });
  });

  it('shows spinner until promise settles', async () => {
    Object.defineProperty(window, 'scrollY', { configurable: true, value: 0 });
    let done!: () => void;
    const onrefresh = vi.fn(() => new Promise<void>((r) => { done = r; }));
    const { container } = render(PullToRefresh, { onrefresh });
    await pull(container.querySelector('[data-ptr]')!, 100, 600);
    await waitFor(() => expect(screen.getByRole('status', { name: '새로고침 중' })).toBeTruthy());
    done();
    await waitFor(() => expect(screen.queryByRole('status', { name: '새로고침 중' })).toBeNull());
  });
});

describe('precacheRecent keeps cached per-day feeds', () => {
  it('does not overwrite an existing per-day entry, but refreshes index/dates', async () => {
    setOnline(true);
    const put = vi.fn(async () => {});
    vi.stubGlobal('caches', {
      open: async () => ({
        put,
        keys: async () => [],
        delete: async () => true,
        match: async (u: string) => (u.endsWith('2026-12-06.json') ? new Response('old') : undefined),
      }),
    });
    vi.stubGlobal('fetch', vi.fn(async (u: RequestInfo | URL) => {
      const body = String(u).endsWith('dates.json') ? JSON.stringify(['2026-12-06', '2026-12-05']) : '{}';
      return new Response(body, { headers: { 'content-type': 'application/json' } });
    }));
    await precacheRecent();
    const urls = put.mock.calls.map((c) => String((c as unknown[])[0]));
    expect(urls.some((u) => u.endsWith('2026-12-06.json'))).toBe(false);
    expect(urls.some((u) => u.endsWith('2026-12-05.json'))).toBe(true);
    expect(urls.some((u) => u.endsWith('index.json'))).toBe(true);
    expect(urls.some((u) => u.endsWith('dates.json'))).toBe(true);
  });
});
