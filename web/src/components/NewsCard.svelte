<script lang="ts">
  // 뉴스 카드(AI 트렌드, 앱 새 기능). 겉: 이미지·제목·출처·시간. 누르면 펼쳐지고 읽음이 된다.
  import { slide } from 'svelte/transition';
  import { relTime } from '../lib/format';
  import { markTexts } from '../lib/glossary';
  import { ms } from '../lib/motion';
  import { markRead, readIds } from '../lib/store';
  import type { Card } from '../lib/types';
  import Badge from './Badge.svelte';
  import SaveButton from './SaveButton.svelte';
  import TermText from './TermText.svelte';
  import Thumb from './Thumb.svelte';

  let {
    card,
    size = 'row',
    focused = false,
  }: { card: Card; size?: 'big' | 'row'; focused?: boolean } = $props();

  const uid = $props.id();
  let open = $state(false);
  const read = $derived($readIds.has(card.id));

  function expand() {
    open = true;
    markRead(card.id);
  }

  function toggle() {
    if (open) open = false;
    else expand();
  }

  // 보관함·검색에서 ?card=<id>로 들어오면 펼쳐 둔다.
  $effect(() => {
    if (focused) expand();
  });

  const clean = (xs: (string | undefined | null)[] | undefined) =>
    (xs ?? []).map((x) => (x ?? '').trim()).filter(Boolean);

  const meta = $derived([card.source, relTime(card.published)].filter(Boolean).join(' · '));
  const summary = $derived(clean(card.summary));
  const tags = $derived(clean(card.tags));
  const terms = $derived((card.terms ?? []).filter((t) => t?.term?.trim() && t?.desc?.trim()));
  const facts = $derived(
    card.section === 'app_update'
      ? [
          { label: '무엇이 바뀌었나', value: card.changed },
          { label: '쓰인 기술', value: card.tech },
          { label: '도메인', value: card.domain },
        ].filter((f): f is { label: string; value: string } => !!f.value?.trim())
      : [],
  );
  const why = $derived(card.section === 'ai' ? card.why?.trim() : '');
  // 요약·왜 중요해요·바뀐 점 글에서 사전 용어에 밑줄(카드마다 첫 등장만). 제목에는 긋지 않는다.
  const marks = $derived(markTexts([...summary, why ?? '', ...facts.map((f) => f.value)]));
  const sumMarks = $derived(marks.slice(0, summary.length));
  const whyMarks = $derived(marks[summary.length] ?? []);
  const factMarks = $derived(marks.slice(summary.length + 1));
</script>

<article class="news {size}" class:open class:read data-card-id={card.id}>
  <div class="head">
    {#if size === 'big'}<Thumb src={card.image} label={card.source} kind="big" />{/if}
    <div class="text">
      <h3 class="title">
        <button
          class="hit"
          type="button"
          aria-expanded={open}
          aria-controls={open ? `${uid}-body` : undefined}
          onclick={toggle}>{card.title}</button
        >
      </h3>
      <div class="meta-row">
        {#if card.backfill}<Badge label="지난 글" />{/if}
        <span class="meta">{meta}</span>
        <SaveButton {card} />
      </div>
    </div>
    {#if size === 'row'}<Thumb src={card.image} label={card.source} kind="row" />{/if}
  </div>

  {#if open}
    <div id="{uid}-body" class="body" transition:slide={{ duration: ms(200) }}>
      <div class="body-in">
        {#if summary.length === 1}
          <p class="summary-one"><TermText pieces={sumMarks[0]} /></p>
        {:else if summary.length > 1}
          <ul class="summary">
            {#each summary as _, i (i)}<li><TermText pieces={sumMarks[i]} /></li>{/each}
          </ul>
        {/if}

        {#if why}
          <div class="why">
            <p class="why-label">왜 중요해요</p>
            <p class="why-text"><TermText pieces={whyMarks} /></p>
          </div>
        {/if}

        {#if terms.length}
          <div class="block">
            <p class="label">용어</p>
            <dl class="terms">
              {#each terms as t, i (i)}
                <div class="term">
                  <dt>{t.term}</dt>
                  <dd>{t.desc}</dd>
                </div>
              {/each}
            </dl>
          </div>
        {/if}

        {#if facts.length}
          <dl class="facts">
            {#each facts as f, i (f.label)}
              <div class="fact">
                <dt>{f.label}</dt>
                <dd><TermText pieces={factMarks[i]} /></dd>
              </div>
            {/each}
          </dl>
        {/if}

        {#if tags.length}
          <ul class="tags" aria-label="태그">
            {#each tags as tag, i (i)}<li>{tag}</li>{/each}
          </ul>
        {/if}

        <a class="origin" href={card.url} target="_blank" rel="noopener noreferrer">
          원문 보기
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 16 16 8M9.5 8H16v6.5" /></svg>
        </a>
      </div>
    </div>
  {/if}
</article>

<style>
  .head {
    position: relative;
  }

  .row .head {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 72px;
    gap: 16px;
    align-items: start;
    padding: 18px 0;
  }

  .big .text {
    margin-top: 14px;
  }

  .title {
    font-weight: 700;
    letter-spacing: -0.02em;
    transition: color 0.2s ease;
  }

  .big .title {
    font-size: var(--title-size);
    line-height: 1.38;
  }

  .row .title {
    font-size: 17px;
    font-weight: 600;
    line-height: 1.45;
  }

  .read:not(.open) .title {
    color: var(--sub);
  }

  /* 제목 버튼이 머리 영역 전체를 덮어서 어디를 눌러도 펼쳐진다 */
  .hit {
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    overflow: hidden;
    width: 100%;
    margin: 0;
    padding: 0;
    border: 0;
    background: none;
    color: inherit;
    font: inherit;
    letter-spacing: inherit;
    text-align: left;
    cursor: pointer;
  }

  .big .hit {
    -webkit-line-clamp: 3;
    line-clamp: 3;
  }

  .open .hit {
    display: block;
    -webkit-line-clamp: unset;
    line-clamp: none;
  }

  .hit::after {
    content: '';
    position: absolute;
    inset: 0;
  }

  .hit:focus-visible {
    outline: none;
  }

  .hit:focus-visible::after {
    border-radius: 12px;
    box-shadow: 0 0 0 2px var(--blue);
  }

  .head:active .hit::after {
    background: var(--pressed);
    border-radius: 12px;
  }

  .meta-row {
    display: flex;
    align-items: center;
    gap: 6px;
    min-height: 20px;
    margin-top: 6px;
  }

  .meta {
    flex: 1;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    font-size: 13px;
    font-weight: 500;
    line-height: 20px;
    color: var(--muted);
  }

  /* 펼친 내용 */
  .big .body-in {
    padding-top: 18px;
  }

  .row .body-in {
    padding-bottom: 20px;
  }

  .summary,
  .tags {
    list-style: none;
    margin: 0;
    padding: 0;
  }

  .summary li {
    position: relative;
    padding-left: 14px;
    font-size: 16px;
    line-height: 1.6;
  }

  .summary li + li {
    margin-top: 6px;
  }

  .summary li::before {
    content: '';
    position: absolute;
    left: 2px;
    top: 0.8em;
    width: 4px;
    height: 4px;
    border-radius: 50%;
    background: var(--muted);
  }

  .summary-one {
    font-size: 16px;
    line-height: 1.65;
  }

  .why {
    margin-top: 16px;
    padding: 14px 16px;
    border-radius: var(--radius-img);
    background: var(--blue-soft);
  }

  .why-label,
  .label {
    font-size: 13px;
    font-weight: 700;
    line-height: 1.4;
  }

  .why-label {
    color: var(--blue);
  }

  .why-text {
    margin-top: 4px;
    font-size: 15px;
    line-height: 1.6;
  }

  .block {
    margin-top: 18px;
  }

  .label {
    color: var(--muted);
  }

  dl {
    margin: 0;
  }

  dd {
    margin: 0;
  }

  .terms {
    margin-top: 8px;
  }

  .term + .term {
    margin-top: 10px;
  }

  .term dt {
    font-size: 15px;
    font-weight: 600;
    line-height: 1.5;
  }

  .term dd {
    margin-top: 2px;
    font-size: 14px;
    line-height: 1.55;
    color: var(--sub);
  }

  .facts {
    margin-top: 16px;
    padding-top: 4px;
    box-shadow: inset 0 0.5px 0 var(--line);
  }

  .fact {
    display: grid;
    grid-template-columns: 96px minmax(0, 1fr);
    gap: 12px;
    padding-top: 12px;
  }

  .fact dt {
    font-size: 14px;
    font-weight: 500;
    line-height: 1.55;
    color: var(--muted);
  }

  .fact dd {
    font-size: 15px;
    line-height: 1.55;
  }

  .tags {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-top: 16px;
  }

  .tags li {
    padding: 4px 10px;
    border-radius: 8px;
    background: var(--chip-bg);
    font-size: 13px;
    font-weight: 600;
    line-height: 1.4;
    color: var(--sub);
  }

  .origin {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 4px;
    height: 48px;
    margin-top: 18px;
    border-radius: var(--radius-img);
    background: var(--chip-bg);
    font-size: 15px;
    font-weight: 600;
    color: var(--text);
    transition: transform 0.12s ease;
  }

  .origin:active {
    transform: scale(0.98);
    filter: brightness(0.96);
  }

  .origin svg {
    width: 18px;
    height: 18px;
    fill: none;
    stroke: currentColor;
    stroke-width: 2;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
</style>
