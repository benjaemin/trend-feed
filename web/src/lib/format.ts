const WEEKDAYS = ['일', '월', '화', '수', '목', '금', '토'];

/** "2026-12-07" → "12/7 (월)". 날짜만 다루므로 시간대와 무관하다. */
export function koDate(date: string): string {
  const [y, m, d] = date.split('-').map(Number);
  const wd = new Date(Date.UTC(y, m - 1, d)).getUTCDay();
  return `${m}/${d} (${WEEKDAYS[wd]})`;
}

const MIN = 60_000;
const HOUR = 60 * MIN;
const DAY = 24 * HOUR;

/** 발행 시각을 "방금", "45분 전", "3시간 전", "2일 전", 7일 넘으면 "11/20"으로. */
export function relTime(iso: string | null | undefined, now: Date = new Date()): string {
  if (!iso) return '';
  const t = Date.parse(iso);
  if (Number.isNaN(t)) return '';
  const diff = now.getTime() - t;
  if (diff < MIN) return '방금';
  if (diff < HOUR) return `${Math.floor(diff / MIN)}분 전`;
  if (diff < DAY) return `${Math.floor(diff / HOUR)}시간 전`;
  if (diff < 7 * DAY) return `${Math.floor(diff / DAY)}일 전`;
  const k = new Date(t + 9 * HOUR); // KST 기준 날짜
  return `${k.getUTCMonth() + 1}/${k.getUTCDate()}`;
}

/** 한국 시간 기준 오늘 날짜 "YYYY-MM-DD". 피드 파일 이름과 같은 기준이다. */
export function todayKst(now: Date = new Date()): string {
  return new Date(now.getTime() + 9 * HOUR).toISOString().slice(0, 10);
}

/** 기록 날짜(YYYY-MM-DD)를 "오늘", "어제", "12/5"로. today도 같은 꼴(todayKst()). */
export function dayLabel(date: string, today: string = todayKst()): string {
  if (date === today) return '오늘';
  const t = Date.parse(`${today}T00:00:00Z`);
  if (Date.parse(`${date}T00:00:00Z`) === t - DAY) return '어제';
  const [, m, d] = date.split('-').map(Number);
  return `${m}/${d}`;
}
