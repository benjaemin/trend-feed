<script lang="ts">
  // PM 실무. 커뮤니티 피드(커리어리) 배치: 글쓴이가 맨 위, 제목, 핵심 번호 목록, 원문 링크 카드, 저장.
  import { relTime } from '../lib/format';
  import { markTexts } from '../lib/glossary';
  import { markRead, readIds } from '../lib/store';
  import type { Card } from '../lib/types';
  import Badge from './Badge.svelte';
  import SaveButton from './SaveButton.svelte';
  import TermText from './TermText.svelte';
  import Thumb, { hueOf, initialOf } from './Thumb.svelte';

  let { card, focused = false }: { card: Card; focused?: boolean } = $props();

  const author = $derived(card.author?.trim() || card.source);
  const org = $derived(card.org?.trim() ?? '');
  // 글쓴이와 소속이 같으면(대체 경로 데이터는 둘 다 출처 이름) 한 번만 쓴다.
  const who = $derived(org && org !== author ? `${author} · ${org}` : author);
  const time = $derived(relTime(card.published));
  const points = $derived((card.points ?? []).map((p) => (p ?? '').trim()).filter(Boolean).slice(0, 3));
  const read = $derived($readIds.has(card.id));
  // 요점 글에서 사전 용어에 밑줄(카드마다 첫 등장만). 제목에는 긋지 않는다.
  const marks = $derived(markTexts(points));

  // 보관함·검색에서 ?card=<id>로 들어오면 읽음으로 둔다(펼칠 것이 없는 카드).
  $effect(() => {
    if (focused) markRead(card.id);
  });
</script>

<article class="post" class:read data-card-id={card.id}>
  <header class="who-row">
    <span class="avatar" style:--h={hueOf(author)} aria-hidden="true">{initialOf(author)}</span>
    <div class="who-text">
      <p class="who">{who}</p>
      <p class="sub">
        {#if card.backfill}<Badge label="지난 글" />{/if}
        {#if time}<span>{time}</span>{/if}
      </p>
    </div>
  </header>

  <h3 class="title">{card.title}</h3>

  {#if points.length}
    <ol class="points">
      {#each points as _, i (i)}<li><TermText pieces={marks[i]} /></li>{/each}
    </ol>
  {/if}

  <a class="link-card" href={card.url} target="_blank" rel="noopener noreferrer" onclick={() => markRead(card.id)}>
    <span class="link-text">
      <span class="link-src">{card.source}</span>
      <span class="link-title">{card.title}</span>
    </span>
    {#if card.image}
      <Thumb src={card.image} label={card.source} kind="icon" />
    {:else}
      <svg class="link-go" viewBox="0 0 24 24" aria-hidden="true"><path d="M8 16 16 8M9.5 8H16v6.5" /></svg>
    {/if}
  </a>

  <footer class="foot">
    <SaveButton {card} />
  </footer>
</article>

<style>
  .who-row {
    display: flex;
    align-items: center;
    gap: 10px;
  }

  .avatar {
    flex: none;
    display: grid;
    place-items: center;
    width: 40px;
    height: 40px;
    border-radius: 50%;
    background: hsl(var(--h) var(--ph-s) var(--ph-bg-l));
    color: hsl(var(--h) 45% var(--ph-fg-l));
    font-size: 16px;
    font-weight: 700;
    line-height: 1;
  }

  .who-text {
    min-width: 0;
    flex: 1;
  }

  .who {
    overflow: hidden;
    font-size: 15px;
    font-weight: 700;
    line-height: 1.4;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .sub {
    display: flex;
    align-items: center;
    gap: 6px;
    min-height: 18px;
    font-size: 13px;
    font-weight: 500;
    line-height: 18px;
    color: var(--muted);
  }

  .title {
    margin-top: 14px;
    font-size: 18px;
    font-weight: 700;
    line-height: 1.45;
    letter-spacing: -0.02em;
    transition: color 0.2s ease;
  }

  .read .title {
    color: var(--sub);
  }

  .points {
    list-style: none;
    counter-reset: pt;
    margin: 10px 0 0;
    padding: 0;
  }

  .points li {
    position: relative;
    counter-increment: pt;
    padding-left: 22px;
    font-size: 15px;
    line-height: 1.6;
    color: var(--text);
  }

  .points li + li {
    margin-top: 6px;
  }

  .points li::before {
    content: counter(pt) '.';
    position: absolute;
    left: 0;
    top: 0;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    color: var(--muted);
  }

  .link-card {
    display: flex;
    align-items: center;
    gap: 12px;
    min-height: 64px;
    margin-top: 16px;
    padding: 12px 14px;
    border-radius: var(--radius-img);
    background: var(--chip-bg);
    transition: transform 0.12s ease;
  }

  .link-card:active {
    transform: scale(0.98);
    filter: brightness(0.96);
  }

  .link-text {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
  }

  .link-src {
    font-size: 12px;
    font-weight: 600;
    line-height: 1.4;
    color: var(--muted);
  }

  .link-title {
    overflow: hidden;
    margin-top: 2px;
    font-size: 14px;
    font-weight: 600;
    line-height: 1.4;
    text-overflow: ellipsis;
    white-space: nowrap;
    color: var(--text);
  }

  .link-go {
    flex: none;
    width: 20px;
    height: 20px;
    fill: none;
    stroke: var(--muted);
    stroke-width: 2;
    stroke-linecap: round;
    stroke-linejoin: round;
  }

  /* 북마크 아이콘은 20px, 누르는 영역은 44px. 위아래 여백은 누르는 영역 안으로 접어 넣는다 */
  .foot {
    display: flex;
    justify-content: flex-end;
    margin-top: -4px;
    margin-bottom: -14px;
  }

  .foot :global(.save) {
    margin: 0 -12px 0 0;
  }
</style>
