export type View = 'today' | 'day' | 'archive' | 'saved' | 'study';
export type Tab = 'today' | 'archive' | 'saved' | 'study';

export interface Route {
  view: View;
  date?: string; // view === 'day'
  focusId?: string; // ?card=<id>
}

const TABS: readonly string[] = ['today', 'archive', 'saved', 'study'];
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;

/**
 * "#/today", "#/day/2026-12-05?card=<id>", "#/archive", "#/saved", "#/study".
 * 알 수 없는 해시는 오늘로 보낸다.
 */
export function parseHash(hash: string): Route {
  const raw = hash.replace(/^#/, '');
  const q = raw.indexOf('?');
  const path = (q < 0 ? raw : raw.slice(0, q)).replace(/^\/+|\/+$/g, '');
  const focusId = q < 0 ? null : new URLSearchParams(raw.slice(q + 1)).get('card');
  const withFocus = (r: Route): Route => (focusId ? { ...r, focusId } : r);

  const [head, arg] = path.split('/');
  if (head === 'day') {
    return arg && DATE_RE.test(arg) ? withFocus({ view: 'day', date: arg }) : { view: 'today' };
  }
  if (head === 'today') return withFocus({ view: 'today' });
  if (TABS.includes(head)) return { view: head as View };
  return { view: 'today' };
}

/** 하단 탭 중 어떤 것을 켤지. 지난 날짜는 보관함에서 들어오므로 보관함. */
export function tabFor(route: Route): Tab {
  return route.view === 'day' ? 'archive' : route.view;
}
