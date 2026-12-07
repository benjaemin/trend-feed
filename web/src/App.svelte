<script lang="ts">
  import { fade } from 'svelte/transition';
  import OfflineBanner from './components/OfflineBanner.svelte';
  import TabBar from './components/TabBar.svelte';
  import TermSheet from './components/TermSheet.svelte';
  import { ms } from './lib/motion';
  import { parseHash, tabFor, type Route } from './lib/router';
  import ArchiveView from './views/ArchiveView.svelte';
  import SavedView from './views/SavedView.svelte';
  import StudyView from './views/StudyView.svelte';
  import TodayView from './views/TodayView.svelte';

  let route: Route = $state(parseHash(location.hash));

  $effect(() => {
    const onHash = () => {
      route = parseHash(location.hash);
      window.scrollTo(0, 0);
    };
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  });

  const key = $derived(`${route.view}/${route.date ?? ''}`);
</script>

<main class="app">
  <OfflineBanner />
  {#key key}
    <div in:fade={{ duration: ms(150) }}>
      {#if route.view === 'today' || route.view === 'day'}
        <TodayView date={route.date} focusId={route.focusId} />
      {:else if route.view === 'archive'}
        <ArchiveView />
      {:else if route.view === 'saved'}
        <SavedView />
      {:else}
        <StudyView />
      {/if}
    </div>
  {/key}
</main>

<TabBar current={tabFor(route)} />
<TermSheet />

<style>
  .app {
    min-height: 100vh;
    min-height: 100dvh;
    padding-top: env(safe-area-inset-top);
    padding-bottom: calc(var(--tab-h) + env(safe-area-inset-bottom) + 24px);
  }
</style>
