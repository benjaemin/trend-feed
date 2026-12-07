<script lang="ts">
  import type { Tab } from '../lib/router';

  let { current }: { current: Tab } = $props();

  const tabs: { id: Tab; label: string }[] = [
    { id: 'today', label: '오늘' },
    { id: 'archive', label: '보관함' },
    { id: 'saved', label: '저장' },
    { id: 'study', label: '공부' },
  ];
</script>

<nav class="tabbar" aria-label="주요 메뉴">
  {#each tabs as tab (tab.id)}
    <a
      class="tab"
      class:active={current === tab.id}
      href={`#/${tab.id}`}
      aria-current={current === tab.id ? 'page' : undefined}
    >
      <svg class="icon" viewBox="0 0 24 24" aria-hidden="true">
        {#if tab.id === 'today'}
          <path
            d="M10.75 3.6a2 2 0 0 1 2.5 0l6.9 5.6c.47.38.75.95.75 1.55V19a2 2 0 0 1-2 2h-3.6a.6.6 0 0 1-.6-.6V16a1.7 1.7 0 0 0-3.4 0v4.4a.6.6 0 0 1-.6.6H5.1a2 2 0 0 1-2-2v-8.25c0-.6.28-1.17.75-1.55z"
          />
        {:else if tab.id === 'archive'}
          <rect x="2.6" y="3.4" width="18.8" height="5.2" rx="1.6" />
          <path
            fill-rule="evenodd"
            d="M3.8 10h16.4v8.4a2.4 2.4 0 0 1-2.4 2.4H6.2a2.4 2.4 0 0 1-2.4-2.4zm5.9 2.6a.95.95 0 0 0 0 1.9h4.6a.95.95 0 0 0 0-1.9z"
          />
        {:else if tab.id === 'saved'}
          <path d="M7 2.8h10a2 2 0 0 1 2 2v15.4a.8.8 0 0 1-1.25.66L12 16.9l-5.75 3.96A.8.8 0 0 1 5 20.2V4.8a2 2 0 0 1 2-2z" />
        {:else}
          <path
            d="M11.3 6.3C9.3 4.7 6.7 4 3.6 4.2a.8.8 0 0 0-.8.8v13.1c0 .46.39.82.85.8 2.9-.12 5.3.5 7.65 1.9z"
          />
          <path
            d="M12.7 6.3c2-1.6 4.6-2.3 7.7-2.1a.8.8 0 0 1 .8.8v13.1c0 .46-.39.82-.85.8-2.9-.12-5.3.5-7.65 1.9z"
          />
        {/if}
      </svg>
      <span class="label">{tab.label}</span>
    </a>
  {/each}
</nav>

<style>
  .tabbar {
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 10;
    display: flex;
    height: calc(var(--tab-h) + env(safe-area-inset-bottom));
    padding: 0 8px env(safe-area-inset-bottom);
    background: var(--tab-bg);
    -webkit-backdrop-filter: saturate(180%) blur(20px);
    backdrop-filter: saturate(180%) blur(20px);
    box-shadow: inset 0 0.5px 0 var(--line);
  }

  .tab {
    flex: 1;
    min-width: 44px;
    height: var(--tab-h);
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 3px;
    color: var(--tab-inactive);
    transition: color 0.15s ease, transform 0.12s ease;
  }

  .tab:active {
    transform: scale(0.94);
  }

  .tab.active {
    color: var(--text);
  }

  .icon {
    width: 24px;
    height: 24px;
    fill: currentColor;
  }

  .label {
    font-size: 11px;
    font-weight: 600;
    line-height: 1;
    letter-spacing: -0.01em;
  }
</style>
