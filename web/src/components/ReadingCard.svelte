<script lang="ts">
  // 오늘의 읽을거리(목업 ①). 위: 기초 글(분야·제목·출처, "이 글에서 알게 되는 것", 읽으러 가기/다 읽었어요, 기초 진행 줄).
  // 아래 구분선 뒤: 그날 새로 나온 설명형 글 한 줄(누르면 원문, 읽음 처리). 둘 중 있는 것만 그린다.
  import { relTime } from '../lib/format';
  import { markReadingRead, readReadings, toggleReadingRead } from '../lib/store';
  import type { Card } from '../lib/types';

  let { cards }: { cards: Card[] } = $props();

  const basic = $derived(cards.find((c) => c.kind === 'basic'));
  const fresh = $derived(cards.find((c) => c.kind === 'fresh'));
  const basicRead = $derived(!!basic && !!$readReadings[basic.id]);
  const freshRead = $derived(!!fresh && !!$readReadings[fresh.id]);

  /** "2024-11" -> "2024.11". 기초 글은 발행 연월만 있다. */
  const ym = (p: string | null) => (p && /^\d{4}-\d{2}$/.test(p) ? p.replace('-', '.') : relTime(p));
  const basicMeta = $derived(basic ? [basic.source, ym(basic.published)].filter(Boolean).join(' · ') : '');
  /** 주제 이름의 ':' 앞(짧게) */
  const topicShort = (t: string | undefined) => (t ?? '').split(':')[0].trim();
  const freshMeta = $derived(
    fresh
      ? [fresh.source, relTime(fresh.published), fresh.topic ? `주제: ${topicShort(fresh.topic)}` : '']
          .filter(Boolean)
          .join(' · ')
      : '',
  );
  const progress = $derived(
    basic?.topic_no && basic?.topic_total ? Math.min(1, basic.topic_no / basic.topic_total) : 0,
  );
</script>

{#if basic || fresh}
  <div class="card reading">
    {#if basic}
      <div class="basic" data-card-id={basic.id}>
        <p class="eyebrow"><span>오늘의 읽을거리</span>{#if basic.track}<span class="dot" aria-hidden="true">·</span><span class="sr-only">, </span>{basic.track}{/if}</p>
        <h3 class="title">{basic.title}</h3>
        {#if basicMeta}<p class="src">{basicMeta}</p>{/if}
        {#if basic.learn?.trim()}
          <div class="learn"><b>이 글에서 알게 되는 것</b>{basic.learn}</div>
        {/if}
        <div class="actions">
          <a class="go" href={basic.url} target="_blank" rel="noopener noreferrer">읽으러 가기</a>
          <button class="done" class:on={basicRead} type="button" aria-pressed={basicRead} onclick={() => toggleReadingRead(basic!)}>
            {#if basicRead}
              <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m5.5 12.5 4 4 9-9" /></svg>
              읽었어요
            {:else}
              다 읽었어요
            {/if}
          </button>
        </div>
        {#if progress}
          <div class="progress">
            <span>{basic.track} 기초 {basic.topic_no}/{basic.topic_total} 주제</span>
            <span class="bar" aria-hidden="true"><i style:width="{progress * 100}%"></i></span>
          </div>
        {/if}
      </div>
    {/if}

    {#if fresh}
      <a
        class="fresh"
        class:alone={!basic}
        class:read={freshRead}
        data-card-id={fresh.id}
        href={fresh.url}
        target="_blank"
        rel="noopener noreferrer"
        onclick={() => markReadingRead(fresh!)}
      >
        <span class="eyebrow"><span>새로 나온 읽을거리</span>{#if fresh.track}<span class="dot" aria-hidden="true">·</span><span class="sr-only">, </span>{fresh.track}{/if}</span>
        <span class="ftitle">{fresh.title}</span>
        <span class="src">{freshMeta}</span>
      </a>
    {/if}
  </div>
{/if}

<style>
  .eyebrow {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 13px;
    font-weight: 600;
    line-height: 1.4;
    color: var(--blue);
  }

  .dot {
    color: var(--muted);
    font-weight: 500;
  }

  .title {
    margin: 8px 0 6px;
    font-size: 19px;
    font-weight: 700;
    line-height: 1.4;
    letter-spacing: -0.02em;
  }

  .src {
    display: block;
    font-size: 13.5px;
    font-weight: 500;
    line-height: 1.45;
    color: var(--muted);
  }

  .basic .src {
    margin-bottom: 14px;
  }

  .learn {
    margin-bottom: 14px;
    padding: 12px 14px;
    border-radius: 14px;
    background: var(--chip-bg);
    font-size: 14.5px;
    line-height: 1.55;
    color: var(--sub);
  }

  .learn b {
    display: block;
    margin-bottom: 2px;
    font-size: 13px;
    font-weight: 600;
    color: var(--muted);
  }

  .actions {
    display: flex;
    gap: 8px;
  }

  .go,
  .done {
    flex: 1;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 4px;
    height: 48px;
    border: 0;
    border-radius: 12px;
    font-size: 15px;
    font-weight: 600;
    cursor: pointer;
    transition:
      transform 0.12s ease,
      background-color 0.2s ease,
      color 0.2s ease;
  }

  .go {
    background: var(--blue);
    color: #fff;
  }

  .done {
    background: var(--chip-bg);
    color: var(--sub);
  }

  .done.on {
    background: var(--blue-soft);
    color: var(--blue);
  }

  .done svg {
    width: 18px;
    height: 18px;
    fill: none;
    stroke: currentColor;
    stroke-width: 2.4;
    stroke-linecap: round;
    stroke-linejoin: round;
  }

  .go:active,
  .done:active {
    transform: scale(0.97);
  }

  .progress {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-top: 12px;
    font-size: 12.5px;
    font-weight: 500;
    color: var(--muted);
    font-variant-numeric: tabular-nums;
  }

  .bar {
    flex: 1;
    height: 4px;
    overflow: hidden;
    border-radius: 2px;
    background: var(--line);
  }

  .bar i {
    display: block;
    height: 100%;
    border-radius: 2px;
    background: var(--blue);
  }

  /* 새 글: 구분선 뒤 한 줄 블록. 블록 전체가 링크다 */
  .fresh {
    display: block;
    margin: 16px calc(-1 * var(--card-pad)) calc(-1 * var(--card-pad));
    padding: 14px var(--card-pad) var(--card-pad);
    border-radius: 0 0 var(--radius) var(--radius);
    box-shadow: inset 0 0.5px 0 var(--line);
    transition: background-color 0.15s ease;
  }

  .fresh.alone {
    margin-top: calc(-1 * var(--card-pad));
    padding-top: var(--card-pad);
    border-radius: var(--radius);
    box-shadow: none;
  }

  .fresh:active {
    background: var(--pressed);
  }

  .ftitle {
    display: block;
    margin: 6px 0 4px;
    font-size: 16.5px;
    font-weight: 700;
    line-height: 1.45;
    letter-spacing: -0.02em;
    color: var(--text);
    transition: color 0.2s ease;
  }

  .fresh.read .ftitle {
    color: var(--sub);
  }
</style>
