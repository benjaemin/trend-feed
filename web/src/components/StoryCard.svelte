<script lang="ts">
  // 국내 AI 도입 사례. 토스피드처럼 긴 글의 앞부분(회사, 제목, 리드)만 보이고,
  // 그 아래 "어떤 문제였나 / 도입한 기술 / 결과"는 아래로 흐려지게 잘려 있다가 "이어서 보기"로 펼친다.
  // 대체 경로 데이터처럼 세 칸이 비어 있으면 펼칠 것이 없으니 리드와 원문 링크만 둔다.
  // 대표 이미지는 넣지 않는다. 기술블로그 썸네일은 제목을 제각각 글꼴로 박아 넣어 화면이 어수선해진다.
  import { tick } from 'svelte';
  import { markTexts } from '../lib/glossary';
  import { markRead } from '../lib/store';
  import type { Card } from '../lib/types';
  import Badge from './Badge.svelte';
  import SaveButton from './SaveButton.svelte';
  import TermText from './TermText.svelte';

  let { card, focused = false }: { card: Card; focused?: boolean } = $props();

  const uid = $props.id();
  let open = $state(false);
  let settled = $state(false); // 펼치는 전환이 끝나면 높이 제한을 푼다
  let moreEl: HTMLElement | undefined = $state();
  let fullH = $state(0);

  const company = $derived(card.company?.trim() || card.source);
  const lead = $derived(card.lead?.trim() || card.summary?.find((s) => s?.trim())?.trim() || '');
  const blocks = $derived(
    [
      { label: '어떤 문제였나', value: card.problem },
      { label: '도입한 기술', value: card.tech },
      { label: '결과', value: card.result },
    ]
      .map((b) => ({ label: b.label, value: (b.value ?? '').trim() }))
      .filter((b) => b.value),
  );
  const hasMore = $derived(blocks.length > 0);
  // 리드·세 칸 글에서 사전 용어에 밑줄(카드마다 첫 등장만). 제목에는 긋지 않는다.
  const marks = $derived(markTexts([lead, ...blocks.map((b) => b.value)]));

  /** 접힌 상태에서 보이는 높이(px). 이 아래는 그라데이션으로 흐려진다. */
  const PEEK = 96; // 첫 칸의 이름표와 두 줄 정도

  function expand() {
    if (moreEl) fullH = moreEl.scrollHeight;
    open = true;
    markRead(card.id);
  }

  /** "이어서 보기"를 눌러 펼친 경우. 버튼이 사라지므로 초점을 펼친 첫 칸 제목으로 옮긴다. */
  async function continueReading() {
    expand();
    await tick();
    moreEl?.querySelector<HTMLElement>('.label')?.focus({ preventScroll: true });
  }

  // 보관함·검색에서 ?card=<id>로 들어오면 펼쳐 둔다.
  $effect(() => {
    if (focused) {
      if (hasMore) expand();
      else markRead(card.id);
    }
  });

  const maxH = $derived(!open ? `${PEEK}px` : settled ? 'none' : `${fullH || 2000}px`);
</script>

<article class="story" class:open data-card-id={card.id}>

  <div class="top">
    <span class="company">{company}</span>
    {#if card.backfill}<Badge label="지난 글" />{/if}
    <span class="spacer"></span>
    <SaveButton {card} />
  </div>

  <h3 class="title">{card.title}</h3>
  {#if lead}<p class="lead"><TermText pieces={marks[0]} /></p>{/if}

  {#if hasMore}
    <div
      bind:this={moreEl}
      id="{uid}-more"
      class="more"
      class:clipped={!open}
      style:max-height={maxH}
      aria-hidden={!open}
      inert={!open}
      ontransitionend={(e) => {
        if (e.target === moreEl && open) settled = true;
      }}
    >
      {#each blocks as b, i (b.label)}
        <section class="block">
          <h4 class="label" tabindex="-1">{b.label}</h4>
          <p class="value"><TermText pieces={marks[i + 1]} /></p>
        </section>
      {/each}
    </div>

    {#if !open}
      <div class="fade-actions">
        <button class="continue" type="button" aria-expanded="false" aria-controls="{uid}-more" onclick={continueReading}
          >이어서 보기</button
        >
      </div>
    {/if}
  {/if}

  {#if open || !hasMore}
    <a class="origin" href={card.url} target="_blank" rel="noopener noreferrer" onclick={() => markRead(card.id)}>
      원문 보기 · {card.source}
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 16 16 8M9.5 8H16v6.5" /></svg>
    </a>
  {/if}
</article>

<style>
  .top {
    display: flex;
    align-items: center;
    gap: 6px;
    min-height: 24px;
  }

  .company {
    display: inline-flex;
    align-items: center;
    height: 24px;
    padding: 0 8px;
    border-radius: 6px;
    background: var(--blue-soft);
    color: var(--blue);
    font-size: 13px;
    font-weight: 700;
    line-height: 1;
    white-space: nowrap;
  }

  .spacer {
    flex: 1;
  }

  .title {
    margin-top: 10px;
    font-size: var(--title-size);
    font-weight: var(--title-weight);
    line-height: 1.38;
    letter-spacing: -0.02em;
  }

  .lead {
    margin-top: 10px;
    font-size: var(--body-size);
    line-height: var(--body-line);
    color: var(--text);
  }

  .more {
    position: relative;
    overflow: hidden;
    transition: max-height 0.2s ease;
  }

  /* 아래로 갈수록 카드 바탕색으로 흐려진다 */
  .more.clipped::after {
    content: '';
    position: absolute;
    inset: 0;
    background: linear-gradient(to bottom, color-mix(in srgb, var(--card) 0%, transparent) 20%, var(--card) 100%);
    pointer-events: none;
  }

  .block {
    padding-top: 18px;
  }

  /* 프로그램으로 옮긴 초점(tabindex=-1)은 마우스·터치로는 안 보이고, 키보드 초점일 때만 옅은 테두리 */
  .label:focus {
    outline: none;
  }

  .label:focus-visible {
    border-radius: 4px;
    outline: 2px solid color-mix(in srgb, var(--blue) 45%, transparent);
    outline-offset: 2px;
  }

  .label {
    margin: 0;
    font-size: 13px;
    font-weight: 700;
    line-height: 1.4;
    color: var(--muted);
  }

  .value {
    margin-top: 4px;
    font-size: var(--body-size);
    line-height: var(--body-line);
  }

  .fade-actions {
    position: relative;
    display: flex;
    justify-content: center;
    margin-top: 6px;
  }

  /* 토스피드 "이어서 보기": 진한 바탕 알약 버튼(다크는 밝은 바탕) */
  .continue {
    height: 44px;
    padding: 0 24px;
    border: 0;
    border-radius: 22px;
    background: var(--text);
    color: var(--card);
    font-size: 15px;
    font-weight: 700;
    cursor: pointer;
    transition: transform 0.12s ease;
  }

  .continue:active {
    transform: scale(0.96);
  }

  .origin {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 4px;
    height: 48px;
    margin-top: 20px;
    padding: 0 16px;
    border-radius: var(--radius-img);
    background: var(--chip-bg);
    font-size: 15px;
    font-weight: 600;
    color: var(--text);
    white-space: nowrap;
    transition: transform 0.12s ease;
  }

  .origin:active {
    transform: scale(0.98);
    filter: brightness(0.96);
  }

  .origin svg {
    flex: none;
    width: 18px;
    height: 18px;
    fill: none;
    stroke: currentColor;
    stroke-width: 2;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
</style>
