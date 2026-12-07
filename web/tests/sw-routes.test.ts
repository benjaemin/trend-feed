import { describe, expect, it } from 'vitest';
import { runtimeCaching } from '../sw-routes';

// SW 라우팅 설정을 직접 읽어, 어떤 주소가 어떤 전략을 타는지 확인한다.
type Fn = (o: { url: URL; request: { destination: string } }) => boolean;
const pick = (path: string) =>
  runtimeCaching.find((r) => (r.urlPattern as Fn)({ url: new URL('https://x.test' + path), request: { destination: '' } }));

describe('SW data routes', () => {
  it('dates.json and index.json are NetworkFirst with 3s timeout in tf-data', () => {
    for (const f of ['dates.json', 'index.json']) {
      const r = pick('/trend-feed/data/' + f)!;
      expect(r.handler).toBe('NetworkFirst');
      expect(r.options?.cacheName).toBe('tf-data');
      expect(r.options?.networkTimeoutSeconds).toBe(3);
    }
  });

  it('per-day feeds are StaleWhileRevalidate in tf-data, max 20', () => {
    const r = pick('/trend-feed/data/2026-12-06.json')!;
    expect(r.handler).toBe('StaleWhileRevalidate');
    expect(r.options?.cacheName).toBe('tf-data');
    expect(r.options?.expiration?.maxEntries).toBe(20);
  });

  it('other paths are not data routes', () => {
    expect(pick('/trend-feed/index.html')).toBeUndefined();
    expect(pick('/trend-feed/data/other.json')).toBeUndefined();
  });
});
