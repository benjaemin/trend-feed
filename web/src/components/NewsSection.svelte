<script lang="ts">
  // 뉴닉 배치: 첫 카드는 큰 이미지 카드, 나머지는 오른쪽 작은 썸네일 목록.
  import type { Card } from '../lib/types';
  import NewsCard from './NewsCard.svelte';

  let { title, cards, focusId }: { title: string; cards: Card[]; focusId?: string } = $props();

  // 큰 칸에는 이미지가 있는 첫 카드를 올린다. 나머지는 원래 순서. 이미지가 하나도 없으면 순서 그대로.
  const ordered = $derived.by(() => {
    const i = cards.findIndex((c) => !!c.image);
    return i > 0 ? [cards[i], ...cards.slice(0, i), ...cards.slice(i + 1)] : cards;
  });
  const first = $derived(ordered[0]);
  const rest = $derived(ordered.slice(1));
</script>

{#if first}
  <div class="card news-section">
    <div class="sec-head">
      <h2 class="sec-title">{title}</h2>
      <span class="sec-count">{cards.length}</span>
    </div>
    <NewsCard card={first} size="big" focused={first.id === focusId} />
    {#if rest.length}
      <ul class="rows">
        {#each rest as c (c.id)}
          <li><NewsCard card={c} size="row" focused={c.id === focusId} /></li>
        {/each}
      </ul>
    {/if}
  </div>
{/if}

<style>
  .news-section {
    padding-bottom: 2px;
  }

  .rows {
    list-style: none;
    margin: 20px 0 0;
    padding: 0;
  }

  .rows li {
    box-shadow: inset 0 0.5px 0 var(--line);
  }
</style>
