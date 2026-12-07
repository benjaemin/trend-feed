<script lang="ts">
  // 오늘 써볼 것. 토스증권 커뮤니티 글에 붙는 종목 카드처럼 작게: 아이콘, 이름, 이유, "써보기".
  import type { TryToday } from '../lib/types';
  import Thumb from './Thumb.svelte';

  let { item }: { item: TryToday } = $props();
</script>

<div class="card try">
  <p class="eyebrow">오늘 써볼 것</p>
  <div class="row">
    <Thumb src={item.icon} label={item.name} kind="icon" />
    <div class="info">
      <p class="name">{item.name}</p>
      {#if item.reason}<p class="reason">{item.reason}</p>{/if}
    </div>
    <a class="go" href={item.link} target="_blank" rel="noopener noreferrer">써보기</a>
  </div>
</div>

<style>
  .try {
    padding: 16px var(--card-pad) 18px;
  }

  .eyebrow {
    font-size: 13px;
    font-weight: 600;
    line-height: 1.4;
    color: var(--blue);
  }

  .row {
    display: flex;
    align-items: center;
    gap: 12px;
    margin-top: 10px;
  }

  .info {
    flex: 1;
    min-width: 0;
  }

  .name {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    font-size: 17px;
    font-weight: 700;
    line-height: 1.4;
    letter-spacing: -0.02em;
  }

  .reason {
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    overflow: hidden;
    margin-top: 2px;
    font-size: 14px;
    line-height: 1.45;
    color: var(--sub);
  }

  .go {
    position: relative;
    flex: none;
    display: inline-flex;
    align-items: center;
    height: 36px;
    padding: 0 14px;
    border-radius: 10px;
    background: var(--blue-soft);
    color: var(--blue);
    font-size: 14px;
    font-weight: 700;
    transition: transform 0.12s ease;
  }

  /* 보이는 버튼은 36px, 누르는 영역은 44px */
  .go::after {
    content: '';
    position: absolute;
    inset: -4px;
  }

  .go:active {
    transform: scale(0.95);
  }
</style>
