import type { RuntimeCaching } from 'workbox-build';

// 서비스 워커 캐시 규칙. 함수는 sw.js로 옮겨 적히므로 바깥 값을 쓰지 않는다. tests/sw-routes.test.ts가 확인한다.
export const runtimeCaching: RuntimeCaching[] = [
  {
    // 날짜 목록·검색 색인: 매일 바뀌므로 온라인이면 항상 새로 받고(3초 넘게 걸리거나 오프라인이면 저장본).
    // 캐시 이름은 offline.ts의 DATA_CACHE와 같아야 한다.
    urlPattern: ({ url }) => /^\/trend-feed\/data\/(dates|index)\.json$/.test(url.pathname),
    handler: 'NetworkFirst',
    options: {
      cacheName: 'tf-data',
      networkTimeoutSeconds: 3,
      cacheableResponse: { statuses: [200] },
    },
  },
  {
    // 날짜별 피드: 발행 뒤 바뀌지 않으니 저장본을 바로 보여 주고 뒤에서 갱신한다.
    urlPattern: ({ url }) => /^\/trend-feed\/data\/\d{4}-\d{2}-\d{2}\.json$/.test(url.pathname),
    handler: 'StaleWhileRevalidate',
    options: {
      cacheName: 'tf-data',
      expiration: { maxEntries: 20 },
      cacheableResponse: { statuses: [200] },
    },
  },
  {
    // 기사 이미지(다른 사이트). 가려진(opaque) 응답도 저장한다.
    urlPattern: ({ request, url }) => request.destination === 'image' && url.origin !== self.location.origin,
    handler: 'CacheFirst',
    options: {
      cacheName: 'tf-img',
      expiration: { maxEntries: 300, maxAgeSeconds: 14 * 24 * 60 * 60 },
      cacheableResponse: { statuses: [0, 200] },
    },
  },
  {
    // Pretendard(CSS와 woff2)
    urlPattern: ({ url }) => url.origin === 'https://cdn.jsdelivr.net',
    handler: 'CacheFirst',
    options: {
      cacheName: 'tf-font',
      expiration: { maxEntries: 60, maxAgeSeconds: 365 * 24 * 60 * 60 },
      cacheableResponse: { statuses: [0, 200] },
    },
  },
];
