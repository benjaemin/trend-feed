<script lang="ts">
  // 글 조각을 그린다. 사전 용어는 점선 밑줄 버튼(누르면 용어 시트). 조각은 카드가 glossary.markTexts로 한꺼번에 만든다.
  import { markTexts, type Piece } from '../lib/glossary';
  import { openTerm, sheetTerm } from '../lib/sheet';

  let { text = '', pieces }: { text?: string; pieces?: Piece[] } = $props();

  const parts = $derived(pieces ?? markTexts([text])[0]);
</script>

{#each parts as p, i (i)}{#if p.term}<button
      class="term"
      class:on={$sheetTerm === p.term}
      type="button"
      aria-label="용어 설명: {p.term}"
      onclick={(e) => {
        e.stopPropagation();
        openTerm(p.term!);
      }}>{p.text}</button
    >{:else}{p.text}{/if}{/each}

<style>
  .term {
    position: relative;
    display: inline;
    margin: 0;
    padding: 0;
    border: 0;
    border-radius: 4px;
    background: none;
    color: inherit;
    font: inherit;
    letter-spacing: inherit;
    line-height: inherit;
    text-align: inherit;
    text-decoration: underline dotted var(--muted);
    text-decoration-thickness: 1.5px;
    text-underline-offset: 4px;
    cursor: pointer;
    -webkit-tap-highlight-color: transparent;
  }

  /* 글줄 높이(약 26px)보다 넓게 눌리도록 위아래로 누름 영역을 넓힌다(44pt) */
  .term::after {
    content: '';
    position: absolute;
    inset: -10px -2px;
  }

  /* 지금 시트에 열린 용어(목업 ②) */
  .term.on,
  .term:active {
    background: var(--blue-soft);
    color: var(--blue);
  }

  .term:focus-visible {
    outline: 2px solid var(--blue);
    outline-offset: 1px;
  }
</style>
