<script lang="ts">
  // 당겨서 새로고침. 터치 전용, 맨 위(scrollY 0)에서 시작한 아래 방향 당김만 받는다.
  import type { Snippet } from 'svelte';
  import { ms } from '../lib/motion';

  const THRESHOLD = 70; // 감쇠를 거친 당김 거리(px)
  const MAX = 120;
  const DAMPING = 0.5;

  let { onrefresh, children }: { onrefresh: () => Promise<unknown>; children?: Snippet } = $props();

  let host: HTMLElement | undefined = $state();
  let dist = $state(0);
  let dragging = $state(false);
  let refreshing = $state(false);

  $effect(() => {
    const el = host;
    if (!el) return;
    let startY = 0;
    let tracking = false;

    const start = (e: TouchEvent) => {
      tracking = false;
      if (refreshing || e.touches.length !== 1 || window.scrollY > 0) return;
      startY = e.touches[0].clientY;
      tracking = true;
    };
    const move = (e: TouchEvent) => {
      if (!tracking) return;
      const dy = e.touches[0].clientY - startY;
      if (dy <= 0 || window.scrollY > 0) {
        // 위로 밀거나 스크롤이 시작되면 일반 스크롤에 맡긴다
        if (dist) dist = 0;
        dragging = false;
        if (dy <= 0) tracking = false;
        return;
      }
      dragging = true;
      dist = Math.min(MAX, dy * DAMPING);
      if (e.cancelable) e.preventDefault(); // iOS 고무줄 스크롤과 겹치지 않게
    };
    const end = async () => {
      if (!tracking) return;
      tracking = false;
      dragging = false;
      if (dist >= THRESHOLD) {
        refreshing = true;
        dist = THRESHOLD * 0.8;
        try {
          await onrefresh();
        } catch {
          /* 실패해도 스피너는 멈춘다 */
        } finally {
          refreshing = false;
          dist = 0;
        }
      } else {
        dist = 0;
      }
    };

    el.addEventListener('touchstart', start, { passive: true });
    el.addEventListener('touchmove', move, { passive: false });
    el.addEventListener('touchend', end, { passive: true });
    el.addEventListener('touchcancel', end, { passive: true });
    return () => {
      el.removeEventListener('touchstart', start);
      el.removeEventListener('touchmove', move);
      el.removeEventListener('touchend', end);
      el.removeEventListener('touchcancel', end);
    };
  });

  const progress = $derived(Math.min(1, dist / THRESHOLD));
  const springMs = $derived(ms(220));
</script>

<div class="ptr" data-ptr bind:this={host}>
  <div class="ind" style:height="{dist}px" style:transition={dragging ? 'none' : `height ${springMs}ms ease`} aria-hidden={!refreshing}>
    {#if refreshing}
      <span class="spin" role="status" aria-label="새로고침 중"></span>
    {:else if dist > 0}
      <span class="arrow" style:opacity={progress} style:transform="rotate({progress >= 1 ? 180 : 0}deg)">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14m0 0-6-6m6 6 6-6" /></svg>
      </span>
    {/if}
  </div>
  {@render children?.()}
</div>

<style>
  .ptr {
    min-height: 100%;
  }

  .ind {
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
  }

  .spin {
    width: 24px;
    height: 24px;
    border: 2.5px solid var(--line);
    border-top-color: var(--blue);
    border-radius: 50%;
    animation: spin 0.8s linear infinite;
  }

  .arrow {
    display: grid;
    place-items: center;
    transition: transform 0.15s ease;
  }

  .arrow svg {
    width: 22px;
    height: 22px;
    fill: none;
    stroke: var(--muted);
    stroke-width: 2.2;
    stroke-linecap: round;
    stroke-linejoin: round;
  }

  @keyframes spin {
    to {
      transform: rotate(360deg);
    }
  }

  /* 움직임 줄이기: 돌지 않고 파란 점 하나로 표시 */
  @media (prefers-reduced-motion: reduce) {
    .spin {
      animation: none;
      border-color: var(--blue);
    }
  }
</style>
