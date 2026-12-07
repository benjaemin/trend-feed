<script lang="ts">
  // 보관함. 검색어·필터가 없으면 날짜별 목록, 있으면 결과 목록. 날짜·결과를 누르면 #/day/<날짜>로 간다.
  import EmptyState from '../components/EmptyState.svelte';
  import Skeleton from '../components/Skeleton.svelte';
  import { loadIndex } from '../lib/api';
  import { koDate } from '../lib/format';
  import { highlight, search, topTags, words } from '../lib/search';
  import { SECTION_TITLES, type IndexEntry, type SectionId } from '../lib/types';

  type State = { kind: 'loading' } | { kind: 'ready'; index: IndexEntry[] } | { kind: 'error' };

  let load = $state<State>({ kind: 'loading' });
  let attempt = $state(0);

  $effect(() => {
    void attempt;
    let cancelled = false;
    load = { kind: 'loading' };
    loadIndex().then(
      (index) => {
        if (!cancelled) load = { kind: 'ready', index: Array.isArray(index) ? index : [] };
      },
      () => {
        if (!cancelled) load = { kind: 'error' };
      },
    );
    return () => {
      cancelled = true;
    };
  });

  let input = $state('');
  let q = $state(''); // 150ms 늦춘 검색어
  let section = $state<SectionId | null>(null);
  let tag = $state<string | null>(null);

  $effect(() => {
    const v = input;
    const t = setTimeout(() => (q = v), 150);
    return () => clearTimeout(t);
  });

  const SECTIONS = Object.keys(SECTION_TITLES) as SectionId[];
  const index = $derived(load.kind === 'ready' ? load.index : []);
  const tags = $derived(topTags(index));
  const active = $derived(q.trim() !== '' || section !== null || tag !== null);
  const ws = $derived(words(q));
  const results = $derived(active ? search(index, q, { section: section ?? undefined, tag: tag ?? undefined }) : []);

  const days = $derived.by(() => {
    const by = new Map<string, IndexEntry[]>();
    for (const e of index) {
      const list = by.get(e.date);
      if (list) list.push(e);
      else by.set(e.date, [e]);
    }
    return [...by.entries()].sort((a, b) => (a[0] < b[0] ? 1 : -1)).map(([date, items]) => ({ date, items }));
  });

  function clear() {
    input = '';
    q = '';
  }
</script>

<section class="page" data-view="archive" data-ready={load.kind !== 'loading'}>
  <header class="page-head">
    <h1 class="page-title">보관함</h1>
  </header>

  {#if load.kind === 'loading'}
    <Skeleton cards={2} />
  {:else if load.kind === 'error'}
    <EmptyState title="보관함을 불러오지 못했어요" desc="인터넷 연결을 확인하고 다시 시도해 주세요.">
      {#snippet icon()}
        <path d="M12 3a9 9 0 1 0 9 9h-2.2A6.8 6.8 0 1 1 12 5.2c1.5 0 2.9.5 4 1.4L13.5 9H21V1.5l-2.6 2.6A9 9 0 0 0 12 3z" />
      {/snippet}
      {#snippet action()}
        <button class="retry" type="button" onclick={() => attempt++}>다시 시도</button>
      {/snippet}
    </EmptyState>
  {:else}
    <form class="field" role="search" onsubmit={(e) => e.preventDefault()}>
      <svg class="mag" viewBox="0 0 24 24" aria-hidden="true">
        <circle cx="10.5" cy="10.5" r="6.2" />
        <path d="m15.4 15.4 4.6 4.6" />
      </svg>
      <input
        type="search"
        enterkeyhint="search"
        placeholder="제목·키워드로 찾기"
        aria-label="검색"
        autocomplete="off"
        autocapitalize="off"
        spellcheck="false"
        bind:value={input}
      />
      {#if input}
        <button class="clear" type="button" aria-label="검색어 지우기" onclick={clear}>
          <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8.5" /><path d="m9 9 6 6m0-6-6 6" /></svg>
        </button>
      {/if}
    </form>

    <div class="chips" aria-label="섹션">
      <button class="chip" class:on={section === null} type="button" aria-pressed={section === null} onclick={() => (section = null)}>
        <span>전체</span>
      </button>
      {#each SECTIONS as id (id)}
        <button
          class="chip"
          class:on={section === id}
          type="button"
          aria-pressed={section === id}
          onclick={() => (section = section === id ? null : id)}
        >
          <span>{SECTION_TITLES[id]}</span>
        </button>
      {/each}
    </div>

    {#if tags.length}
      <div class="chips tags" aria-label="태그">
        {#each tags as t (t)}
          <button class="chip tag" class:on={tag === t} type="button" aria-pressed={tag === t} onclick={() => (tag = tag === t ? null : t)}>
            <span>#{t}</span>
          </button>
        {/each}
      </div>
    {/if}

    {#if active}
      <p class="count" aria-live="polite">검색 결과 {results.length}개</p>
      {#if results.length}
        <ul class="list card">
          {#each results as r (r.id)}
            <li>
              <a class="row result" href="#/day/{r.date}?card={r.id}">
                <span class="label">{SECTION_TITLES[r.section] ?? r.section}</span>
                <span class="rtitle">{#each highlight(r.title, ws) as seg}{#if seg.hit}<mark>{seg.text}</mark>{:else}{seg.text}{/if}{/each}</span>
                <span class="meta">{r.source} · {koDate(r.date)}</span>
              </a>
            </li>
          {/each}
        </ul>
      {:else}
        <EmptyState title="검색 결과가 없어요" desc="다른 단어로 찾거나 선택한 섹션·태그를 풀어 보세요.">
          {#snippet icon()}
            <path d="M10.5 3a7.5 7.5 0 0 1 5.9 12.1l4.2 4.2-1.4 1.4-4.2-4.2A7.5 7.5 0 1 1 10.5 3zm0 2a5.5 5.5 0 1 0 0 11 5.5 5.5 0 0 0 0-11z" />
          {/snippet}
        </EmptyState>
      {/if}
    {:else if days.length}
      <ul class="list card">
        {#each days as d (d.date)}
          <li>
            <a class="row day" href="#/day/{d.date}">
              <span class="daytext">
                <span class="dhead"><strong>{koDate(d.date)}</strong><span class="n">카드 {d.items.length}개</span></span>
                {#each d.items.filter((e) => e.section !== 'reading').slice(0, 2) as it (it.id)}
                  <span class="peek">{it.title}</span>
                {/each}
              </span>
              <svg class="chev" viewBox="0 0 24 24" aria-hidden="true"><path d="m9.5 5.5 6.5 6.5-6.5 6.5" /></svg>
            </a>
          </li>
        {/each}
      </ul>
    {:else}
      <EmptyState title="지난 피드가 여기에 쌓여요" desc="피드가 발행되면 날짜별로 모아 보여 드려요.">
        {#snippet icon()}
          <rect x="2.6" y="3.4" width="18.8" height="5.2" rx="1.6" />
          <path
            fill-rule="evenodd"
            d="M3.8 10h16.4v8.4a2.4 2.4 0 0 1-2.4 2.4H6.2a2.4 2.4 0 0 1-2.4-2.4zm5.9 2.6a.95.95 0 0 0 0 1.9h4.6a.95.95 0 0 0 0-1.9z"
          />
        {/snippet}
      </EmptyState>
    {/if}
  {/if}
</section>

<style>
  .field {
    position: relative;
    display: flex;
    align-items: center;
    height: 48px;
    border-radius: 14px;
    background: var(--card);
  }

  .field input {
    flex: 1;
    min-width: 0;
    height: 100%;
    padding: 0 4px 0 44px;
    border: 0;
    outline: 0;
    background: none;
    color: var(--text);
    font: inherit;
    font-size: 16px; /* 16px 미만이면 iOS가 확대한다 */
    letter-spacing: -0.01em;
    appearance: none;
    -webkit-appearance: none;
  }

  .field input::placeholder {
    color: var(--muted);
  }

  .field input::-webkit-search-cancel-button {
    display: none;
  }

  .field:focus-within {
    box-shadow: 0 0 0 2px var(--blue);
  }

  .mag {
    position: absolute;
    left: 15px;
    width: 20px;
    height: 20px;
    fill: none;
    stroke: var(--muted);
    stroke-width: 2;
    stroke-linecap: round;
    pointer-events: none;
  }

  .clear {
    flex: none;
    display: grid;
    place-items: center;
    width: 44px;
    height: 44px;
    padding: 0;
    border: 0;
    background: none;
    cursor: pointer;
  }

  .clear svg {
    width: 20px;
    height: 20px;
    stroke: var(--muted);
    stroke-width: 2;
    stroke-linecap: round;
    fill: none;
  }

  .clear circle {
    fill: var(--muted);
    stroke: none;
    opacity: 0.35;
  }

  .clear path {
    stroke: var(--card);
  }

  .chips {
    display: flex;
    gap: 6px;
    margin: 4px -20px 0;
    padding: 0 20px;
    overflow-x: auto;
    scrollbar-width: none;
  }

  .chips::-webkit-scrollbar {
    display: none;
  }

  .tags {
    margin-top: -4px;
  }

  .chip {
    flex: none;
    display: grid;
    place-items: center;
    height: 44px;
    padding: 0;
    border: 0;
    background: none;
    cursor: pointer;
  }

  .chip span {
    display: inline-flex;
    align-items: center;
    height: 34px;
    padding: 0 14px;
    border-radius: 17px;
    background: var(--card);
    color: var(--sub);
    font-size: 14px;
    font-weight: 600;
    white-space: nowrap;
    transition:
      background-color 0.2s ease,
      color 0.2s ease,
      transform 0.12s ease;
  }

  .chip:active span {
    transform: scale(0.95);
  }

  .chip.on span {
    background: var(--text);
    color: var(--card);
  }

  .tag span {
    background: none;
    box-shadow: inset 0 0 0 1px var(--line);
    color: var(--muted);
    font-weight: 500;
  }

  .tag.on span {
    background: var(--blue-soft);
    box-shadow: none;
    color: var(--blue);
    font-weight: 600;
  }

  .count {
    margin: 12px 4px 10px;
    font-size: 14px;
    font-weight: 600;
    color: var(--muted);
  }

  .field + .chips {
    margin-top: 8px;
  }

  .list {
    list-style: none;
    margin: 12px 0 0;
    padding: 4px 0;
  }

  .count + .list {
    margin-top: 0;
  }

  li + li .row {
    box-shadow: inset 0 0.5px 0 var(--line);
  }

  .row {
    display: flex;
    min-height: 64px;
    padding: 14px var(--card-pad);
    transition: background-color 0.15s ease;
  }

  .row:active {
    background: var(--pressed);
  }

  .day {
    align-items: center;
    gap: 12px;
  }

  .daytext {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  .dhead {
    display: flex;
    align-items: baseline;
    gap: 8px;
  }

  .dhead strong {
    font-size: 17px;
    font-weight: 700;
    letter-spacing: -0.02em;
  }

  .n {
    font-size: 14px;
    font-weight: 500;
    color: var(--muted);
  }

  .peek {
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
    font-size: 14px;
    line-height: 1.5;
    color: var(--muted);
  }

  .chev {
    flex: none;
    width: 20px;
    height: 20px;
    fill: none;
    stroke: var(--muted);
    stroke-width: 2;
    stroke-linecap: round;
    stroke-linejoin: round;
  }

  .result {
    flex-direction: column;
    align-items: flex-start;
    gap: 4px;
  }

  .label {
    font-size: 12px;
    font-weight: 600;
    color: var(--blue);
  }

  .rtitle {
    display: -webkit-box;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
    font-size: 16px;
    font-weight: 600;
    line-height: 1.45;
    letter-spacing: -0.015em;
  }

  mark {
    background: var(--blue-soft);
    color: var(--blue);
    border-radius: 3px;
    padding: 0 1px;
  }

  .meta {
    font-size: 13px;
    color: var(--muted);
  }

  .retry {
    height: 44px;
    padding: 0 22px;
    border: 0;
    border-radius: 14px;
    background: var(--blue);
    color: #fff;
    font-size: 16px;
    font-weight: 600;
    cursor: pointer;
  }
</style>
