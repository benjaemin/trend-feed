import { describe, expect, it } from 'vitest';
import { parseHash, tabFor } from '../src/lib/router';

describe('parseHash', () => {
  it('defaults to today', () => {
    expect(parseHash('')).toEqual({ view: 'today' });
    expect(parseHash('#')).toEqual({ view: 'today' });
    expect(parseHash('#/')).toEqual({ view: 'today' });
    expect(parseHash('#/nope')).toEqual({ view: 'today' });
  });

  it('parses tab routes', () => {
    expect(parseHash('#/today')).toEqual({ view: 'today' });
    expect(parseHash('#/archive')).toEqual({ view: 'archive' });
    expect(parseHash('#/saved')).toEqual({ view: 'saved' });
    expect(parseHash('#/study')).toEqual({ view: 'study' });
  });

  it('parses day route with card focus', () => {
    expect(parseHash('#/day/2026-12-05?card=abc123def456')).toEqual({
      view: 'day', date: '2026-12-05', focusId: 'abc123def456',
    });
    expect(parseHash('#/day/2026-12-05')).toEqual({ view: 'day', date: '2026-12-05' });
  });

  it('falls back to today for a bad day date', () => {
    expect(parseHash('#/day/12-05')).toEqual({ view: 'today' });
    expect(parseHash('#/day/')).toEqual({ view: 'today' });
  });

  it('keeps card focus on today', () => {
    expect(parseHash('#/today?card=x1')).toEqual({ view: 'today', focusId: 'x1' });
  });

  it('ignores trailing slash', () => {
    expect(parseHash('#/archive/')).toEqual({ view: 'archive' });
  });
});

describe('tabFor', () => {
  it('maps day to archive tab', () => {
    expect(tabFor({ view: 'day', date: '2026-12-05' })).toBe('archive');
    expect(tabFor({ view: 'today' })).toBe('today');
    expect(tabFor({ view: 'study' })).toBe('study');
  });
});
