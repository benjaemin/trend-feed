<script lang="ts">
  // 요즘 뜨는 신규 앱. 앱스토어 한국 무료 순위에서 고른 앱을 토스 카드 하나에 담는다.
  // 각 줄: 순위, 앱 아이콘, 이름, 한 줄 설명, 고른 이유(장르)·없으면 출처 칩, 열기·저장.
  // 줄을 누르면 "왜 뜨나요"가 펼쳐지고 읽음이 된다.
  import { untrack } from 'svelte';
  import { slide } from 'svelte/transition';
  import { ms } from '../lib/motion';
  import { markRead, readIds } from '../lib/store';
  import type { Card } from '../lib/types';
  import Badge from './Badge.svelte';
  import SaveButton from './SaveButton.svelte';
  import Thumb from './Thumb.svelte';

  let { title, cards, focusId }: { title: string; cards: Card[]; focusId?: string } = $props();

  const uid = $props.id();

  // rank 순서로 세운다(없으면 받은 순서 그대로 뒤로). 보이는 번호는 1부터 차례대로.
  const sorted = $derived(
    cards
      .map((c, i) => ({ c, i }))
      .sort((a, b) => (a.c.rank ?? Infinity) - (b.c.rank ?? Infinity) || a.i - b.i)
      .map((x) => x.c),
  );

  let opened = $state<Record<string, boolean>>({});

  const whyOf = (c: Card) => c.why_hot?.trim() ?? '';

  /** 고른 이유 한 줄. 예: "새로 나온 앱 · 생산성". 이유가 없는 지난 피드는 빈 문자열(출처 칩을 보인다). */
  function trendOf(c: Card): string {
    const trend = c.trend?.trim();
    if (!trend) return '';
    const genre = c.genre?.trim();
    return genre ? `${trend} · ${genre}` : trend;
  }

  /** 출처 칩 이름. 파이프라인 출처는 "Product Hunt" 또는 "App Store"다. */
  function sourceLabel(src: string): string {
    if (/app\s*store/i.test(src)) return 'App Store';
    if (/product\s*hunt/i.test(src)) return 'Product Hunt';
    return src;
  }

  function toggle(c: Card) {
    if (!whyOf(c)) {
      markRead(c.id);
      return;
    }
    const next = !opened[c.id];
    opened[c.id] = next;
    if (next) markRead(c.id);
  }

  // 보관함·검색에서 ?card=<id>로 들어오면 그 줄을 펼쳐 둔다.
  $effect(() => {
    const id = focusId;
    if (!id) return;
    const c = sorted.find((x) => x.id === id);
    if (!c) return;
    untrack(() => {
      if (whyOf(c)) opened[c.id] = true;
      markRead(c.id);
    });
  });
</script>

{#if sorted.length}
  <div class="card rank-section">
    <div class="sec-head">
      <h2 class="sec-title">{title}</h2>
      <span class="sec-count">{sorted.length}</span>
    </div>
    <ol class="ranks">
      {#each sorted as c, i (c.id)}
        {@const why = whyOf(c)}
        {@const open = !!why && !!opened[c.id]}
        {@const oneLiner = c.one_liner?.trim()}
        {@const trend = trendOf(c)}
        <li class="row" class:open class:read={$readIds.has(c.id)} data-card-id={c.id}>
          <div class="head">
            <span class="rank" class:top={i < 3}>{i + 1}</span>
            <Thumb src={c.icon} label={c.title} kind="app" />
            <div class="text">
              <h3 class="name">
                {#if why}
                  <button
                    class="hit"
                    type="button"
                    aria-expanded={open}
                    aria-controls={open ? `${uid}-${c.id}` : undefined}
                    onclick={() => toggle(c)}>{c.title}</button
                  >
                {:else}
                  <button class="hit" type="button" onclick={() => toggle(c)}>{c.title}</button>
                {/if}
              </h3>
              {#if oneLiner}<p class="one-liner">{oneLiner}</p>{/if}
              <div class="meta-row">
                {#if trend}
                  <span class="trend">{trend}</span>
                {:else}
                  <span class="src">{sourceLabel(c.source)}</span>
                {/if}
                {#if c.backfill}<Badge label="지난 글" />{/if}
                {#if why}
                  <span class="chev" aria-hidden="true">
                    왜 뜨나요
                    <svg viewBox="0 0 24 24"><path d="m7 10 5 5 5-5" /></svg>
                  </span>
                {/if}
              </div>
            </div>
            <div class="acts">
              <a
                class="go"
                href={c.url}
                target="_blank"
                rel="noopener noreferrer"
                aria-label="{c.title} 열기"
                onclick={() => markRead(c.id)}>열기</a
              >
              <SaveButton card={c} />
            </div>
          </div>
          {#if open}
            <div id="{uid}-{c.id}" class="why-wrap" transition:slide={{ duration: ms(200) }}>
              <div class="why">
                <p class="why-label">왜 뜨나요</p>
                <p class="why-text">{why}</p>
              </div>
            </div>
          {/if}
        </li>
      {/each}
    </ol>
  </div>
{/if}

<style>
  .rank-section {
    padding-bottom: 6px;
  }

  .ranks {
    list-style: none;
    margin: 0;
    padding: 0;
  }

  .row + .row {
    box-shadow: inset 0 0.5px 0 var(--line);
  }

  .head {
    position: relative;
    display: grid;
    grid-template-columns: 24px 44px minmax(0, 1fr) auto; /* 순위 칸: 두 자리(10)도 한 줄 */
    gap: 12px;
    align-items: start;
    padding: 16px 0;
  }

  .row:first-child .head {
    padding-top: 4px;
  }

  .rank {
    font-size: 17px;
    font-weight: 700;
    line-height: 44px;
    text-align: center;
    font-variant-numeric: tabular-nums;
    letter-spacing: -0.02em;
    white-space: nowrap;
    color: var(--muted);
  }

  .rank.top {
    color: var(--blue);
  }

  .text {
    min-width: 0;
  }

  .name {
    font-size: 16px;
    font-weight: 700;
    line-height: 1.4;
    letter-spacing: -0.02em;
    transition: color 0.2s ease;
  }

  .read:not(.open) .name {
    color: var(--sub);
  }

  /* 이름 버튼이 줄 전체를 덮어서 어디를 눌러도 펼쳐진다 */
  .hit {
    display: block;
    overflow: hidden;
    width: 100%;
    margin: 0;
    padding: 0;
    border: 0;
    background: none;
    color: inherit;
    font: inherit;
    letter-spacing: inherit;
    text-align: left;
    text-overflow: ellipsis;
    white-space: nowrap;
    cursor: pointer;
  }

  .hit::after {
    content: '';
    position: absolute;
    inset: 0;
  }

  .hit:focus-visible {
    outline: none;
  }

  .hit:focus-visible::after {
    border-radius: 12px;
    box-shadow: 0 0 0 2px var(--blue);
  }

  .head:active .hit::after {
    background: var(--pressed);
    border-radius: 12px;
  }

  .one-liner {
    overflow: hidden;
    margin-top: 2px;
    font-size: 14px;
    line-height: 1.45;
    text-overflow: ellipsis;
    white-space: nowrap;
    color: var(--sub);
  }

  .meta-row {
    display: flex;
    align-items: center;
    gap: 6px;
    min-height: 20px;
    margin-top: 6px;
  }

  .src {
    flex: none;
    display: inline-flex;
    align-items: center;
    height: 20px;
    padding: 0 6px;
    border-radius: 6px;
    background: var(--chip-bg);
    font-size: 12px;
    font-weight: 600;
    line-height: 1;
    white-space: nowrap;
    color: var(--muted);
  }

  /* 고른 이유: 칩 대신 흐린 작은 글자. 길면 말줄임(왜 뜨나요 표시는 남긴다) */
  .trend {
    min-width: 0;
    overflow: hidden;
    font-size: 12px;
    font-weight: 600;
    line-height: 20px;
    text-overflow: ellipsis;
    white-space: nowrap;
    color: var(--muted);
  }

  .chev {
    flex: none;
    display: inline-flex;
    align-items: center;
    gap: 1px;
    margin-left: 2px;
    font-size: 12px;
    font-weight: 600;
    white-space: nowrap;
    color: var(--muted);
  }

  .chev svg {
    width: 14px;
    height: 14px;
    fill: none;
    stroke: currentColor;
    stroke-width: 2.2;
    stroke-linecap: round;
    stroke-linejoin: round;
    transition: transform 0.2s ease;
  }

  .open .chev svg {
    transform: rotate(180deg);
  }

  .acts {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
  }

  .go {
    position: relative;
    z-index: 1; /* 줄 전체 누름 영역 위 */
    display: inline-flex;
    align-items: center;
    height: 32px;
    padding: 0 12px;
    border-radius: 10px;
    background: var(--blue-soft);
    color: var(--blue);
    font-size: 14px;
    font-weight: 700;
    white-space: nowrap;
    transition: transform 0.12s ease;
  }

  /* 보이는 버튼은 32px, 누르는 영역은 44px */
  .go::after {
    content: '';
    position: absolute;
    inset: -6px -4px;
  }

  .go:active {
    transform: scale(0.95);
  }

  /* "열기" 누름 영역은 위아래로 6px 늘어난다(32px → 44px, 아래 끝 = 38px).
     저장 버튼 44px 상자는 그 아래(8px 간격 - 2px = 38px)부터 시작해 두 영역이 겹치지 않는다. */
  .acts :global(.save) {
    margin: -2px -12px -12px;
  }

  .why-wrap {
    padding: 0 0 16px 32px;
  }

  .why {
    padding: 12px 14px;
    border-radius: var(--radius-sm);
    background: var(--blue-soft);
  }

  .why-label {
    font-size: 13px;
    font-weight: 700;
    line-height: 1.4;
    color: var(--blue);
  }

  .why-text {
    margin-top: 2px;
    font-size: 15px;
    line-height: 1.55;
  }
</style>
