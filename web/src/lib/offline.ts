// 오프라인 준비. 앱이 시작되면 최근 피드를 미리 저장해서 지하철에서도 열리게 한다.
// SW(vite.config.ts)가 data/*.json을 같은 이름의 캐시(tf-data)에서 꺼내 주므로(dates·index는 NetworkFirst라 온라인이면 새 본문), 여기서도 그 캐시에 직접 넣는다.
// (첫 방문에는 SW가 아직 페이지를 잡지 못해서, SW를 거치는 fetch에만 기대면 캐시가 비게 된다.)

export const DATA_CACHE = 'tf-data';
const KEEP_DAYS = 14;

/** 최신 n개 날짜. 입력 순서에 기대지 않는다. */
export function datesToPrecache(dates: string[], n = KEEP_DAYS): string[] {
  return [...new Set(dates)].sort().reverse().slice(0, n);
}

const dataUrl = (name: string) => import.meta.env.BASE_URL + 'data/' + name;

async function fetchJson(url: string): Promise<Response | null> {
  const res = await fetch(url, { cache: 'no-cache' });
  if (!res.ok) return null;
  // SPA 대체 응답(HTML 200)은 저장하지 않는다
  if (/text\/html/i.test(res.headers.get('content-type') ?? '')) return null;
  return res;
}

/** 최근 14일 피드, index.json, dates.json을 캐시에 채운다. 온라인일 때만, 오류는 삼킨다. */
export async function precacheRecent(): Promise<void> {
  try {
    if (typeof navigator !== 'undefined' && navigator.onLine === false) return;
    if (typeof caches === 'undefined') return;
    const cache = await caches.open(DATA_CACHE);

    const datesRes = await fetchJson(dataUrl('dates.json'));
    if (!datesRes) return;
    const dates = datesToPrecache((await datesRes.clone().json()) as string[]);
    await cache.put(dataUrl('dates.json'), datesRes);

    const names = ['index.json', ...dates.map((d) => `${d}.json`)];
    await Promise.all(
      names.map(async (name) => {
        try {
          // 날짜별 피드는 발행 뒤 바뀌지 않는다. 이미 저장돼 있으면 건드리지 않아 SW가 갱신한 본문을 덮어쓰지 않는다.
          if (name !== 'index.json' && (await cache.match(dataUrl(name)))) return;
          const res = await fetchJson(dataUrl(name));
          if (res) await cache.put(dataUrl(name), res);
        } catch (e) {
          console.debug('[offline] 저장 실패', name, e);
        }
      }),
    );

    // 14일이 지난 피드는 캐시에서 치운다
    const keep = new Set(names.map(dataUrl));
    for (const req of await cache.keys()) {
      const path = new URL(req.url, location.href).pathname;
      if (/\/data\/\d{4}-\d{2}-\d{2}\.json$/.test(path) && !keep.has(path)) await cache.delete(req);
    }
  } catch (e) {
    console.debug('[offline] 미리 저장 건너뜀', e);
  }
}
