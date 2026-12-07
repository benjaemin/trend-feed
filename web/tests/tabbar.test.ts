import { render, screen } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import TabBar from '../src/components/TabBar.svelte';

describe('TabBar', () => {
  it('shows four tabs and marks the current one', () => {
    render(TabBar, { current: 'archive' });
    const links = screen.getAllByRole('link');
    expect(links.map((a) => a.textContent?.trim())).toEqual(['오늘', '보관함', '저장', '공부']);
    expect(links.map((a) => a.getAttribute('href'))).toEqual(['#/today', '#/archive', '#/saved', '#/study']);
    expect(screen.getByRole('link', { current: 'page' }).textContent?.trim()).toBe('보관함');
  });
});
