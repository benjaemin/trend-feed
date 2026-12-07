<script lang="ts">
  // 오늘 화면(지난 날짜 화면도 같다). 모든 섹션을 위에서 아래로 이어서 보여 준다.
  import { tick } from 'svelte';
  import EmptyState from '../components/EmptyState.svelte';
  import NewsSection from '../components/NewsSection.svelte';
  import PullToRefresh from '../components/PullToRefresh.svelte';
  import PersonPost from '../components/PersonPost.svelte';
  import ReadingCard from '../components/ReadingCard.svelte';
  import RankList from '../components/RankList.svelte';
  import SectionNav from '../components/SectionNav.svelte';
  import Skeleton from '../components/Skeleton.svelte';
  import StoryCard from '../components/StoryCard.svelte';
  import TryTodayCard from '../components/TryTodayCard.svelte';
  import { FetchError, loadFeed, loadLatestFeed, NoFeedError } from '../lib/api';
  import { koDate, todayKst } from '../lib/format';
  import { ms, scrollBehavior } from '../lib/motion';
  import { readIds } from '../lib/store';
  import { SECTION_TITLES, type DailyFeed, type SectionId } from '../lib/types';

  let { date, focusId }: { date?: string; focusId?: string } = $props();

  type State =
    | { kind: 'loading' }
    | { kind: 'ready'; feed: DailyFeed; isToday: boolean }
    | { kind: 'none' }
    | { kind: 'missing' }
    | { kind: 'error' };

  let load = $state<State>({ kind: 'loading' });
  let attempt = $state(0);

  /** 피드를 불러와 화면 상태로 바꾼다. 실패하면 오류 상태를 돌려준다. */
  async function fetchState(want: string | undefined): Promise<State> {
    const today = todayKst();
    try {
      const r = want
        ? { feed: await loadFeed(want), isToday: want === today }
        : await loadLatestFeed(today);
      return { kind: 'ready', ...r };
    } catch (e) {
      if (e instanceof NoFeedError) return { kind: 'none' };
      if (want && e instanceof FetchError && e.status === 404) return { kind: 'missing' };
      return { kind: 'error' };
    }
  }

  $effect(() => {
    const want = date;
    void attempt;
    let cancelled = false;
    load = { kind: 'loading' };
    fetchState(want).then((s) => {
      if (!cancelled) load = s;
    });
    return () => {
      cancelled = true;
    };
  });

  /** 당겨서 새로고침: 화면은 그대로 두고 피드와 날짜를 다시 읽는다. 실패하면 지금 화면을 유지한다. */
  async function refresh() {
    const s = await fetchState(date);
    if (s.kind === 'ready' || load.kind !== 'ready') load = s;
  }

  const isPast = $derived(!!date);

  // 홈 화면 앱은 다시 실행되지 않고 이어서 열리는 일이 많다. 다시 보일 때 오늘 피드가 아니면 새로 읽는다(I7).
  $effect(() => {
    if (date) return;
    const onVisible = () => {
      if (document.visibilityState !== 'visible') return;
      const stale = load.kind !== 'ready' || !load.isToday || load.feed.date !== todayKst();
      if (stale) void refresh();
    };
    document.addEventListener('visibilitychange', onVisible);
    window.addEventListener('pageshow', onVisible);
    return () => {
      document.removeEventListener('visibilitychange', onVisible);
      window.removeEventListener('pageshow', onVisible);
    };
  });

  /** 섹션 바로가기 칩 이름 */
  const SHORT: Record<SectionId, string> = {
    reading: '읽을거리',
    ai: 'AI',
    app_update: '앱 새 기능',
    new_apps: '신규 앱',
    adoption: '도입 사례',
    pm: 'PM',
  };

  // 카드가 없는 섹션은 숨긴다. 오늘의 읽을거리는 '오늘 써볼 것' 바로 아래에 따로 그린다.
  const allSections = $derived(load.kind === 'ready' ? load.feed.sections.filter((s) => s.cards.length > 0) : []);
  const reading = $derived(allSections.find((s) => s.id === 'reading'));
  const sections = $derived(allSections.filter((s) => s.id !== 'reading'));
  const navItems = $derived(
    [...(reading ? [reading] : []), ...sections].map((s) => ({ id: s.id, label: SHORT[s.id] ?? s.title })),
  );
  const cardIds = $derived(sections.flatMap((s) => s.cards.map((c) => c.id)));
  const readCount = $derived(cardIds.filter((id) => $readIds.has(id)).length);
  const titleOf = (s: { id: SectionId; title: string }) => s.title || SECTION_TITLES[s.id] || s.id;

  let page: HTMLElement | undefined = $state();

  // ?card=<id>로 들어오면 데이터를 불러온 뒤 그 카드로 스크롤한다(펼치기는 각 카드 컴포넌트가 한다).
  $effect(() => {
    const id = focusId;
    if (load.kind !== 'ready' || !id) return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    tick().then(() => {
      if (cancelled || !page) return;
      const el = Array.from(page.querySelectorAll<HTMLElement>('[data-card-id]')).find(
        (e) => e.dataset.cardId === id,
      );
      el?.scrollIntoView({ behavior: scrollBehavior(), block: 'start' });
      // 뒤 섹션 카드는 펼침(200ms 슬라이드)이 끝나며 높이가 바뀌어 위치가 어긋난다. 끝난 뒤 한 번 더 맞춘다.
      timer = setTimeout(() => {
        if (!cancelled) el?.scrollIntoView({ behavior: scrollBehavior(), block: 'start' });
      }, ms(260));
    });
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  });
</script>

<PullToRefresh onrefresh={refresh}>
<section class="page" bind:this={page} data-view={isPast ? 'day' : 'today'} data-ready={load.kind !== 'loading'} data-focus={focusId}>
  <header class="page-head">
    {#if isPast}
      <a class="back" href="#/archive">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14.5 5.5 8 12l6.5 6.5" /></svg>
        보관함
      </a>
      <h1 class="page-title">{koDate(date!)}</h1>
    {:else}
      <h1 class="page-title">
        오늘
        {#if load.kind === 'ready'}<span class="date">{koDate(load.feed.date)}</span>{/if}
      </h1>
    {/if}
  </header>

  {#if load.kind === 'loading'}
    <Skeleton cards={3} />
  {:else if load.kind === 'ready'}
    {@const feed = load.feed}
    {#if !isPast && !load.isToday}
      <div class="banner" role="status">
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path
            d="M12 2.5a9.5 9.5 0 1 1 0 19 9.5 9.5 0 0 1 0-19zm0 4.4a1.15 1.15 0 0 0-1.15 1.15v4.5a1.15 1.15 0 0 0 2.3 0v-4.5A1.15 1.15 0 0 0 12 6.9zm0 8.6a1.2 1.2 0 1 0 0 2.4 1.2 1.2 0 0 0 0-2.4z"
          />
        </svg>
        <p>오늘 피드 준비 중이에요 · 최근 피드를 보여 드려요</p>
      </div>
    {/if}

    {#if allSections.length}
      <SectionNav items={navItems} read={readCount} total={cardIds.length} />
    {/if}

    {#if feed.try_today}
      <div class="try-wrap"><TryTodayCard item={feed.try_today} /></div>
    {/if}

    {#if reading}
      <div class="sec" id="sec-reading"><ReadingCard cards={reading.cards} /></div>
    {/if}

    {#each sections as s (s.id)}
      <div class="sec" id="sec-{s.id}">
        {#if s.id === 'ai' || s.id === 'app_update'}
          <NewsSection title={titleOf(s)} cards={s.cards} {focusId} />
        {:else if s.id === 'new_apps'}
          <RankList title={titleOf(s)} cards={s.cards} {focusId} />
        {:else}
          <div class="card stack">
            <div class="sec-head">
              <h2 class="sec-title">{titleOf(s)}</h2>
              <span class="sec-count">{s.cards.length}</span>
            </div>
            {#each s.cards as c (c.id)}
              <div class="stack-item">
                {#if s.id === 'adoption'}
                  <StoryCard card={c} focused={c.id === focusId} />
                {:else}
                  <PersonPost card={c} focused={c.id === focusId} />
                {/if}
              </div>
            {/each}
          </div>
        {/if}
      </div>
    {/each}

    {#if !allSections.length && !feed.try_today}
      <EmptyState title="이날은 보여 줄 글이 없어요" desc="새 글이 모이면 여기에 보여 드릴게요.">
        {#snippet icon()}
          <path d="M7 2.5a1 1 0 0 1 1 1v1h8v-1a1 1 0 1 1 2 0v1h.5A2.5 2.5 0 0 1 21 7v11.5a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 18.5V7a2.5 2.5 0 0 1 2.5-2.5H6v-1a1 1 0 0 1 1-1zM5 9.5v9a.5.5 0 0 0 .5.5h13a.5.5 0 0 0 .5-.5v-9z" />
        {/snippet}
      </EmptyState>
    {/if}
  {:else if load.kind === 'none'}
    <EmptyState title="아직 발행된 피드가 없어요" desc="매일 아침 6시에 새 피드가 올라와요.">
      {#snippet icon()}
        <path d="M12 2.5a9.5 9.5 0 1 1 0 19 9.5 9.5 0 0 1 0-19zm0 3.8a1.1 1.1 0 0 0-1.1 1.1V12c0 .3.12.58.33.78l3 3a1.1 1.1 0 1 0 1.56-1.56l-2.69-2.68V7.4A1.1 1.1 0 0 0 12 6.3z" />
      {/snippet}
    </EmptyState>
  {:else if load.kind === 'missing'}
    <EmptyState title="이날은 피드가 없어요" desc="보관함에서 다른 날짜를 골라 주세요.">
      {#snippet icon()}
        <path d="M7 2.5a1 1 0 0 1 1 1v1h8v-1a1 1 0 1 1 2 0v1h.5A2.5 2.5 0 0 1 21 7v11.5a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 18.5V7a2.5 2.5 0 0 1 2.5-2.5H6v-1a1 1 0 0 1 1-1zM5 9.5v9a.5.5 0 0 0 .5.5h13a.5.5 0 0 0 .5-.5v-9z" />
      {/snippet}
    </EmptyState>
  {:else}
    <EmptyState title="피드를 불러오지 못했어요" desc="인터넷 연결을 확인하고 다시 시도해 주세요.">
      {#snippet icon()}
        <path d="M12 2.5a9.5 9.5 0 1 1 0 19 9.5 9.5 0 0 1 0-19zm0 4.4a1.15 1.15 0 0 0-1.15 1.15v4.5a1.15 1.15 0 0 0 2.3 0v-4.5A1.15 1.15 0 0 0 12 6.9zm0 8.6a1.2 1.2 0 1 0 0 2.4 1.2 1.2 0 0 0 0-2.4z" />
      {/snippet}
      {#snippet action()}
        <button class="retry" type="button" onclick={() => attempt++}>다시 시도</button>
      {/snippet}
    </EmptyState>
  {/if}
</section>
</PullToRefresh>

<style>
  .date {
    margin-left: 6px;
    color: var(--muted);
    font-weight: 600;
  }

  .back {
    display: inline-flex;
    align-items: center;
    gap: 2px;
    min-height: 44px;
    margin: -10px 0 0 -8px;
    padding: 0 8px 0 2px;
    color: var(--sub);
    font-size: 15px;
    font-weight: 600;
  }

  .back svg {
    width: 22px;
    height: 22px;
    fill: none;
    stroke: currentColor;
    stroke-width: 2;
    stroke-linecap: round;
    stroke-linejoin: round;
  }

  .banner {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-bottom: 12px;
    padding: 14px 16px;
    border-radius: 16px;
    background: var(--blue-soft);
    color: var(--text);
    font-size: 14px;
    font-weight: 500;
    line-height: 1.45;
  }

  .banner svg {
    flex: none;
    width: 20px;
    height: 20px;
    fill: var(--blue);
  }

  .try-wrap,
  .sec {
    margin-bottom: 12px;
  }

  /* 도입 사례·PM: 섹션 카드 하나에 글을 세로로 쌓고 사이에 얇은 선 */
  .stack-item + .stack-item {
    margin-top: 24px;
    padding-top: 24px;
    box-shadow: inset 0 0.5px 0 var(--line);
  }

  .retry {
    min-width: 120px;
    height: 48px;
    padding: 0 24px;
    border: 0;
    border-radius: 14px;
    background: var(--blue);
    color: #fff;
    font-size: 16px;
    font-weight: 600;
    cursor: pointer;
  }

  .retry:active {
    filter: brightness(0.92);
  }
</style>
