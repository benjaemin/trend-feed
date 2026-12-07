<script lang="ts">
  // 북마크 토글. 아이콘은 20px이지만 누르는 영역은 44×44다.
  import { savedIds, toggleSaved } from '../lib/store';
  import type { Card } from '../lib/types';

  let { card }: { card: Card } = $props();
  const on = $derived($savedIds.has(card.id));

  function onclick(e: MouseEvent) {
    e.stopPropagation();
    toggleSaved(card);
  }
</script>

<button class="save" class:on type="button" aria-label="{card.title} 저장" aria-pressed={on} {onclick}>
  <svg viewBox="0 0 24 24" aria-hidden="true">
    <path d="M7 3.5h10a1.5 1.5 0 0 1 1.5 1.5v15.1a.6.6 0 0 1-.95.49L12 16.75l-5.55 3.84a.6.6 0 0 1-.95-.49V5A1.5 1.5 0 0 1 7 3.5z" />
  </svg>
</button>

<style>
  .save {
    position: relative;
    z-index: 1; /* 카드 전체 누름 영역 위 */
    flex: none;
    display: grid;
    place-items: center;
    width: 44px;
    height: 44px;
    margin: -12px -12px -12px 0;
    padding: 0;
    border: 0;
    border-radius: 50%;
    background: none;
    color: var(--muted);
    cursor: pointer;
    transition: transform 0.12s ease;
  }

  .save:active {
    transform: scale(0.88);
  }

  svg {
    width: 20px;
    height: 20px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.8;
    stroke-linejoin: round;
  }

  .on {
    color: var(--blue);
  }

  .on svg {
    fill: currentColor;
  }
</style>
