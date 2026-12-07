<script lang="ts">
  // 공부 탭(목업 ③). 가르치지 않고 기록만 보여 준다: 만난 용어(시트를 연 용어), 읽은 글, 읽은 글로 거친 주제.
  // 주제 목록은 tools/build_reading_basics.py가 기초 목록에서 만든 reading-topics.json(분야별 주제 순서·짧은 이름).
  import EmptyState from '../components/EmptyState.svelte';
  import { dayLabel, todayKst } from '../lib/format';
  import { lookup, shortDef } from '../lib/glossary';
  import readingTopics from '../lib/reading-topics.json';
  import { openTerm } from '../lib/sheet';
  import { readReadings, seenTerms } from '../lib/store';

  type Tab = 'terms' | 'reads';
  let tab = $state<Tab>('terms');

  const TRACKS = ['기획', 'AI', '개발'] as const;
  const TOPICS = readingTopics as Record<string, { no: number; topic: string; short: string }[]>;

  const today = todayKst();
  const weekAgo = new Date(Date.parse(`${today}T00:00:00Z`) - 6 * 24 * 60 * 60 * 1000).toISOString().slice(0, 10);

  // 최근 순: 날짜 내림차순, 같은 날이면 나중에 만난 것(저장 순서 뒤쪽)이 위
  const terms = $derived(
    Object.entries($seenTerms)
      .map(([term, date], i) => ({ term, date, i, def: shortDef(lookup(term)?.def) }))
      .sort((a, b) => (a.date === b.date ? b.i - a.i : a.date < b.date ? 1 : -1)),
  );
  const groups = $derived(
    [
      { label: '이번 주', items: terms.filter((t) => t.date >= weekAgo) },
      { label: '지난 기록', items: terms.filter((t) => t.date < weekAgo) },
    ].filter((g) => g.items.length),
  );

  const reads = $derived(
    Object.values($readReadings)
      .map((r, i) => ({ ...r, i }))
      .sort((a, b) => (a.date === b.date ? b.i - a.i : a.date < b.date ? 1 : -1)),
  );
  const covered = $derived(new Set(reads.map((r) => `${r.track}|${r.topic}`)));
  const shortOf = (track: string | undefined, topic: string | undefined) =>
    TOPICS[track ?? '']?.find((t) => t.topic === topic)?.short ?? (topic ?? '').split(':')[0].trim();

</script>

<section class="page" data-view="study" data-ready="true">
  <header class="page-head">
    <h1 class="page-title">공부</h1>
  </header>

  <div class="stats">
    <div class="stat card"><b>{terms.length}</b><span>만난 용어</span></div>
    <div class="stat card"><b>{reads.length}</b><span>읽은 글</span></div>
  </div>

  <div class="seg" role="tablist" aria-label="공부 기록">
    <button
      type="button"
      role="tab"
      id="study-tab-terms"
      aria-selected={tab === 'terms'}
      aria-controls="study-panel"
      class:on={tab === 'terms'}
      onclick={() => (tab = 'terms')}><span>만난 용어</span></button
    >
    <button
      type="button"
      role="tab"
      id="study-tab-reads"
      aria-selected={tab === 'reads'}
      aria-controls="study-panel"
      class:on={tab === 'reads'}
      onclick={() => (tab = 'reads')}><span>읽은 글</span></button
    >
  </div>

  <div id="study-panel" role="tabpanel" aria-labelledby={tab === 'terms' ? 'study-tab-terms' : 'study-tab-reads'}>
    {#if tab === 'terms'}
      {#if groups.length}
        {#each groups as g (g.label)}
          <div class="card block">
            <p class="glabel">{g.label}</p>
            <ul class="tlist">
              {#each g.items as t (t.term)}
                <li>
                  <button type="button" class="row" aria-label="용어 다시 보기: {t.term}" onclick={() => openTerm(t.term)}>
                    <span class="text">
                      <span class="t">{t.term}</span>
                      {#if t.def}<span class="d">{t.def}</span>{/if}
                    </span>
                    <span class="when">{dayLabel(t.date, today)}</span>
                  </button>
                </li>
              {/each}
            </ul>
          </div>
        {/each}
      {:else}
        <EmptyState title="아직 만난 용어가 없어요" desc="피드 글에서 점선 밑줄 친 용어를 누르면 여기에 모여요.">
          {#snippet icon()}
            <path d="M11.3 6.3C9.3 4.7 6.7 4 3.6 4.2a.8.8 0 0 0-.8.8v13.1c0 .46.39.82.85.8 2.9-.12 5.3.5 7.65 1.9z" />
            <path d="M12.7 6.3c2-1.6 4.6-2.3 7.7-2.1a.8.8 0 0 1 .8.8v13.1c0 .46-.39.82-.85.8-2.9-.12-5.3.5-7.65 1.9z" />
          {/snippet}
        </EmptyState>
      {/if}
    {:else}
      {#if reads.length}
        <div class="card block">
          <p class="glabel">최근 읽은 글</p>
          <ul class="tlist">
            {#each reads as r (r.id)}
              <li>
                <a class="row" href={r.url} target="_blank" rel="noopener noreferrer">
                  <span class="text">
                    <span class="t">{r.title}</span>
                    <span class="d">{[r.track, shortOf(r.track, r.topic), r.source].filter(Boolean).join(' · ')}</span>
                  </span>
                  <span class="when">{dayLabel(r.date, today)}</span>
                </a>
              </li>
            {/each}
          </ul>
        </div>
      {:else}
        <EmptyState title="아직 읽은 글이 없어요" desc="오늘의 읽을거리에서 '다 읽었어요'를 누르면 여기에 쌓여요.">
          {#snippet icon()}
            <path d="M6 2.8h8.6L19 7.2v12.6a1.4 1.4 0 0 1-1.4 1.4H6a1.4 1.4 0 0 1-1.4-1.4V4.2A1.4 1.4 0 0 1 6 2.8zm2.2 8.4a.9.9 0 0 0 0 1.8h7.6a.9.9 0 0 0 0-1.8zm0 3.8a.9.9 0 0 0 0 1.8h5a.9.9 0 0 0 0-1.8z" />
          {/snippet}
        </EmptyState>
      {/if}

      {#each TRACKS as track (track)}
        {#if TOPICS[track]?.length}
          <div class="card block" role="group" aria-label="읽은 글로 거친 주제 · {track}">
            <p class="glabel">읽은 글로 거친 주제 · {track}</p>
            <ul class="cover">
              {#each TOPICS[track] as t (t.no)}
                <li class:on={covered.has(`${track}|${t.topic}`)} title={t.topic}>{t.short}</li>
              {/each}
            </ul>
          </div>
        {/if}
      {/each}
    {/if}
  </div>
</section>

<style>
  .stats {
    display: flex;
    gap: 8px;
    margin-bottom: 12px;
  }

  .stat {
    flex: 1;
    padding: 14px 16px;
    border-radius: 18px;
  }

  .stat b {
    display: block;
    font-size: 22px;
    font-weight: 700;
    line-height: 1.3;
    font-variant-numeric: tabular-nums;
  }

  .stat span {
    font-size: 13px;
    font-weight: 500;
    color: var(--muted);
  }

  .seg {
    display: flex;
    margin-bottom: 12px;
    padding: 3px;
    border-radius: 12px;
    background: var(--line);
  }

  .seg button {
    flex: 1;
    height: 44px;
    padding: 0;
    border: 0;
    border-radius: 10px;
    background: none;
    color: var(--sub);
    font-size: 14.5px;
    font-weight: 600;
    cursor: pointer;
    transition:
      background-color 0.2s ease,
      color 0.2s ease;
  }

  .seg button.on {
    background: var(--card);
    color: var(--text);
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.06);
  }

  .block {
    margin-bottom: 12px;
    padding-top: 16px;
    padding-bottom: 8px;
  }

  .glabel {
    margin-bottom: 4px;
    font-size: 13px;
    font-weight: 600;
    color: var(--muted);
  }

  .tlist {
    list-style: none;
    margin: 0;
    padding: 0;
  }

  .tlist li + li {
    box-shadow: inset 0 0.5px 0 var(--line);
  }

  .row {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 10px;
    width: 100%;
    min-height: 44px;
    padding: 11px 0;
    border: 0;
    background: none;
    color: inherit;
    font: inherit;
    text-align: left;
    cursor: pointer;
  }

  .row:active {
    opacity: 0.6;
  }

  .text {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
  }

  .t {
    font-size: 15.5px;
    font-weight: 600;
    line-height: 1.45;
  }

  .d {
    overflow: hidden;
    margin-top: 2px;
    font-size: 13.5px;
    line-height: 1.45;
    color: var(--sub);
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .when {
    flex: none;
    font-size: 12.5px;
    color: var(--muted);
    font-variant-numeric: tabular-nums;
  }

  .cover {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    list-style: none;
    margin: 4px 0 8px;
    padding: 0;
  }

  .cover li {
    padding: 4px 8px;
    border-radius: 8px;
    background: var(--chip-bg);
    color: var(--muted);
    font-size: 12.5px;
    font-weight: 500;
    line-height: 1.4;
  }

  .cover li.on {
    background: var(--blue-soft);
    color: var(--blue);
    font-weight: 600;
  }
</style>
