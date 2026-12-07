<script lang="ts" module>
  export interface NavItem {
    id: string; // 섹션 요소 id는 sec-<id>
    label: string;
  }
</script>

<script lang="ts">
  // 섹션 바로가기. 위에 붙어 다니고(sticky), 칩을 누르면 해당 섹션으로 부드럽게 스크롤한다.
  // 스크롤하면 지금 보고 있는 섹션 칩이 켜진다. 오른쪽에 "읽음 n/m".
  import { scrollBehavior } from '../lib/motion';

  let { items, read, total }: { items: NavItem[]; read: number; total: number } = $props();

  let nav: HTMLElement | undefined = $state();
  let chips: HTMLElement | undefined = $state();
  let active = $state('');
  let stuck = $state(false);
  let lockUntil = 0; // 칩을 눌러 스크롤하는 동안은 관찰 결과로 칩을 바꾸지 않는다

  const current = $derived(items.some((it) => it.id === active) ? active : (items[0]?.id ?? ''));
  const sectionEl = (id: string) => document.getElementById(`sec-${id}`);

  function go(id: string) {
    active = id;
    lockUntil = Date.now() + 900;
    sectionEl(id)?.scrollIntoView({ behavior: scrollBehavior(), block: 'start' });
  }

  /** sticky top 값(px). 안전 영역 env()가 계산된 값이다. */
  const stickyTop = () => (nav ? parseFloat(getComputedStyle(nav).top) || 0 : 0);

  // 지금 보이는 섹션 따라가기
  $effect(() => {
    if (typeof IntersectionObserver === 'undefined' || !nav) return;
    const els = items.map((it) => sectionEl(it.id)).filter((e): e is HTMLElement => !!e);
    const visible = new Set<string>();
    const top = Math.round(stickyTop() + nav.offsetHeight + 8);
    const io = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          const id = (e.target as HTMLElement).id.slice(4);
          if (e.isIntersecting) visible.add(id);
          else visible.delete(id);
        }
        if (Date.now() < lockUntil) return;
        const first = items.find((it) => visible.has(it.id));
        if (first) active = first.id;
      },
      { rootMargin: `-${top}px 0px -55% 0px` },
    );
    els.forEach((el) => io.observe(el));
    return () => io.disconnect();
  });

  // 위에 붙었는지(붙으면 아래 선과 상태 표시줄 뒤 바탕을 그린다), 맨 아래면 마지막 섹션 켜기
  $effect(() => {
    if (!nav) return;
    let raf = 0;
    const check = () => {
      raf = 0;
      if (!nav) return;
      stuck = nav.getBoundingClientRect().top <= stickyTop() + 0.5 && window.scrollY > 0;
      const atBottom = window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4;
      if (atBottom && items.length && Date.now() >= lockUntil) active = items[items.length - 1].id;
    };
    const onScroll = () => {
      if (!raf) raf = requestAnimationFrame(check);
    };
    check();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => {
      window.removeEventListener('scroll', onScroll);
      if (raf) cancelAnimationFrame(raf);
    };
  });

  // 켜진 칩이 칩 줄 밖에 있으면 보이게 옮긴다(세로 스크롤은 건드리지 않음)
  $effect(() => {
    const id = current;
    if (!chips) return;
    const chip = chips.querySelector<HTMLElement>(`[data-id="${id}"]`);
    if (!chip) return;
    const left = chip.offsetLeft - 20;
    const right = chip.offsetLeft + chip.offsetWidth + 20 - chips.clientWidth;
    if (chips.scrollLeft > left) chips.scrollTo?.({ left, behavior: scrollBehavior() });
    else if (chips.scrollLeft < right) chips.scrollTo?.({ left: right, behavior: scrollBehavior() });
  });
</script>

<nav class="secnav" class:stuck aria-label="섹션 바로가기" bind:this={nav}>
  <div class="chips" bind:this={chips}>
    {#each items as it (it.id)}
      <button
        class="chip"
        class:on={current === it.id}
        type="button"
        data-id={it.id}
        aria-current={current === it.id ? 'true' : undefined}
        onclick={() => go(it.id)}
      >
        <span>{it.label}</span>
      </button>
    {/each}
  </div>
  <p class="count" aria-live="polite">읽음 {read}/{total}</p>
</nav>

<style>
  .secnav {
    position: sticky;
    top: env(safe-area-inset-top);
    z-index: 5;
    display: flex;
    align-items: center;
    height: var(--nav-h);
    margin: 0 calc(-1 * var(--page-x)) 12px;
    background: var(--bg);
    transition: box-shadow 0.2s ease;
  }

  /* 붙었을 때 상태 표시줄 뒤를 가린다 */
  .secnav::before {
    content: '';
    position: absolute;
    left: 0;
    right: 0;
    bottom: 100%;
    height: env(safe-area-inset-top);
    background: var(--bg);
    visibility: hidden;
  }

  .stuck {
    box-shadow: 0 0.5px 0 var(--line);
  }

  .stuck::before {
    visibility: visible;
  }

  .chips {
    flex: 1;
    min-width: 0;
    display: flex;
    gap: 6px;
    height: 100%;
    align-items: center;
    padding: 0 16px 0 var(--page-x);
    overflow-x: auto;
    scrollbar-width: none;
    -webkit-mask-image: linear-gradient(to right, #000 calc(100% - 20px), transparent);
    mask-image: linear-gradient(to right, #000 calc(100% - 20px), transparent);
  }

  .chips::-webkit-scrollbar {
    display: none;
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

  .count {
    flex: none;
    padding: 0 var(--page-x) 0 4px;
    font-size: 13px;
    font-weight: 600;
    color: var(--muted);
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
</style>
