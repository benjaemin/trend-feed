<script lang="ts">
  // 용어 설명 시트(App에 하나). 아래에서 올라오고 뒤는 어둡게. 배경을 누르거나, 아래로 끌거나, Esc로 닫는다.
  // 분류, 용어, 뜻, "회의에서 이렇게 써" 예문, (있으면) 구성요소, 관련 용어 칩(누르면 그 용어로 바뀐다).
  import { tick } from 'svelte';
  import { fade, fly } from 'svelte/transition';
  import { lookup } from '../lib/glossary';
  import { ms } from '../lib/motion';
  import { closeTerm, openTerm, sheetTerm } from '../lib/sheet';

  const entry = $derived($sheetTerm ? lookup($sheetTerm) : undefined);
  const related = $derived((entry?.related ?? []).filter((r) => r !== entry?.term && !!lookup(r)));
  const items = $derived((entry?.parts?.items ?? []).filter((x) => x?.trim()));
  // 사전 예문은 따옴표 없이 온다. 시트에서 “ ”로 감싼다(이미 감싸 있으면 벗기고 다시).
  const example = $derived((entry?.example ?? '').trim().replace(/^["“'‘]+|["”'’]+$/g, ''));

  let sheet: HTMLElement | undefined = $state();
  let dragY = $state(0);
  let startY: number | null = null;
  let returnFocus: HTMLElement | null = null;

  const CLOSE_AT = 80; // 이만큼(px) 끌어 내리면 닫는다

  // 열리면 시트로 초점을 옮기고, 닫히면 연 자리로 돌려준다. 뒤 화면은 스크롤하지 않는다.
  $effect(() => {
    if (!entry) return;
    returnFocus ??= document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const root = document.documentElement;
    const prev = root.style.overflow;
    root.style.overflow = 'hidden';
    tick().then(() => sheet?.focus({ preventScroll: true }));
    return () => {
      root.style.overflow = prev;
    };
  });

  $effect(() => {
    if ($sheetTerm === null && returnFocus) {
      returnFocus.focus?.({ preventScroll: true });
      returnFocus = null;
    }
  });

  // 다른 용어로 바뀌면 위로
  $effect(() => {
    void entry;
    if (sheet) sheet.scrollTop = 0;
  });

  function onKey(e: KeyboardEvent) {
    if (e.key === 'Escape' && $sheetTerm) closeTerm();
  }

  function down(e: PointerEvent) {
    if (sheet && sheet.scrollTop > 0) return; // 내용을 스크롤하는 중이면 끌기가 아니다
    if ((e.target as HTMLElement).closest('button')) return;
    startY = e.clientY;
    (e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId);
  }

  function move(e: PointerEvent) {
    if (startY === null) return;
    dragY = Math.max(0, e.clientY - startY);
  }

  function up() {
    if (startY === null) return;
    startY = null;
    if (dragY > CLOSE_AT) closeTerm();
    dragY = 0;
  }
</script>

<svelte:window onkeydown={onKey} />

{#if entry}
  <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
  <div class="dim" onclick={closeTerm} transition:fade={{ duration: ms(180) }}></div>
  <div
    bind:this={sheet}
    class="sheet"
    class:dragging={dragY > 0}
    role="dialog"
    aria-modal="true"
    aria-labelledby="term-sheet-title"
    tabindex="-1"
    style:transform={dragY ? `translateY(${dragY}px)` : undefined}
    onpointerdown={down}
    onpointermove={move}
    onpointerup={up}
    onpointercancel={up}
    transition:fly={{ y: 480, duration: ms(240), opacity: 1 }}
  >
    <div class="grab" aria-hidden="true"></div>
    <button class="close sr-only" type="button" onclick={closeTerm}>닫기</button>
    <p class="cat">{entry.cat}</p>
    <h2 id="term-sheet-title" class="name">{entry.term}</h2>
    <p class="def">{entry.def}</p>
    {#if example}
      <div class="ex"><b>회의에서 이렇게 써</b>“{example}”</div>
    {/if}
    {#if items.length}
      <div class="parts">
        <p class="h">{entry.parts?.title || '구성요소'}</p>
        <ol>
          {#each items as it, i (i)}<li>{it}</li>{/each}
        </ol>
      </div>
    {/if}
    {#if related.length}
      <div class="rel" aria-label="관련 용어">
        {#each related as r (r)}
          <button type="button" class="chip" onclick={() => openTerm(lookup(r)?.term ?? r)}><span>{r}</span></button>
        {/each}
      </div>
    {/if}
  </div>
{/if}

<style>
  .dim {
    position: fixed;
    inset: 0;
    z-index: 30;
    background: rgba(0, 0, 0, 0.35);
  }

  @media (prefers-color-scheme: dark) {
    .dim {
      background: rgba(0, 0, 0, 0.6);
    }
  }

  .sheet {
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 31;
    max-width: 640px;
    max-height: 72vh;
    max-height: 72dvh;
    margin: 0 auto;
    overflow-y: auto;
    overscroll-behavior: contain;
    padding: 12px 22px calc(34px + env(safe-area-inset-bottom));
    border-radius: 24px 24px 0 0;
    background: var(--card);
    box-shadow: 0 -8px 30px rgba(0, 0, 0, 0.12);
    outline: none;
    touch-action: pan-y;
    transition: transform 0.2s ease;
  }

  .sheet.dragging {
    transition: none;
  }

  .grab {
    width: 36px;
    height: 4px;
    margin: 0 auto 16px;
    border-radius: 2px;
    background: var(--line);
  }

  .cat {
    font-size: 12.5px;
    font-weight: 600;
    line-height: 1.4;
    color: var(--blue);
  }

  .name {
    margin: 4px 0 8px;
    font-size: 22px;
    font-weight: 700;
    line-height: 1.35;
    letter-spacing: -0.02em;
  }

  .def {
    margin-bottom: 14px;
    font-size: 16px;
    line-height: 1.6;
  }

  .ex {
    margin-bottom: 14px;
    padding: 12px 14px;
    border-radius: 14px;
    background: var(--chip-bg);
    font-size: 14.5px;
    line-height: 1.55;
    color: var(--sub);
  }

  .ex b {
    display: block;
    margin-bottom: 2px;
    font-size: 12.5px;
    font-weight: 600;
    color: var(--muted);
  }

  .parts {
    padding-top: 12px;
    box-shadow: inset 0 0.5px 0 var(--line);
  }

  .parts .h {
    margin-bottom: 8px;
    font-size: 14px;
    font-weight: 700;
  }

  .parts ol {
    margin: 0;
    padding-left: 20px;
    font-size: 14.5px;
    line-height: 1.6;
    color: var(--sub);
  }

  .rel {
    display: flex;
    flex-wrap: wrap;
    gap: 0 6px;
    margin-top: 6px;
  }

  /* 보이는 칩은 30px, 누르는 영역은 44px */
  .chip {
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
    height: 30px;
    padding: 0 11px;
    border-radius: 999px;
    background: var(--chip-bg);
    color: var(--sub);
    font-size: 13px;
    font-weight: 600;
    transition: transform 0.12s ease;
  }

  .chip:active span {
    transform: scale(0.95);
  }

  .close:focus-visible {
    position: static;
    width: auto;
    height: auto;
    clip: auto;
  }
</style>
