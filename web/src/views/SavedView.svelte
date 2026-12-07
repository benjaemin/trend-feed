<script lang="ts">
  // 저장한 카드. 목록은 localStorage에서 오므로 오프라인에서도 보인다.
  // 눌렀을 때: index.json에서 카드의 날짜를 찾으면 그날 피드의 그 카드로, 못 찾으면(오프라인에 index가 없거나 14일 밖) 원문을 새 탭으로 연다.
  import EmptyState from '../components/EmptyState.svelte';
  import SaveButton from '../components/SaveButton.svelte';
  import Thumb from '../components/Thumb.svelte';
  import { loadIndex } from '../lib/api';
  import { savedCards, savedIds } from '../lib/store';
  import { SECTION_TITLES } from '../lib/types';

  // savedIds가 바뀔 때마다 다시 읽는다(savedCards는 반응형이 아니다).
  const cards = $derived.by(() => {
    void $savedIds;
    return savedCards();
  });

  let dateOf = $state<Record<string, string>>({});

  $effect(() => {
    let cancelled = false;
    loadIndex().then(
      (list) => {
        if (cancelled || !Array.isArray(list)) return;
        dateOf = Object.fromEntries(list.map((e) => [e.id, e.date]));
      },
      () => {
        /* 오프라인 등: 원문 링크로 연다 */
      },
    );
    return () => {
      cancelled = true;
    };
  });
</script>

<section class="page" data-view="saved" data-ready="true">
  <header class="page-head">
    <h1 class="page-title">저장</h1>
    {#if cards.length}<p class="page-sub">{cards.length}개</p>{/if}
  </header>

  {#if cards.length}
    <ul class="list card">
      {#each cards as c (c.id)}
        {@const date = dateOf[c.id]}
        <li class="item" data-card-id={c.id}>
          <a
            class="row"
            href={date ? `#/day/${date}?card=${c.id}` : c.url}
            target={date ? undefined : '_blank'}
            rel={date ? undefined : 'noopener noreferrer'}
          >
            <Thumb src={c.image} label={c.source || c.title} kind="row" />
            <span class="text">
              <h2 class="title">{c.title}</h2>
              <span class="meta">{SECTION_TITLES[c.section] ?? c.section}{c.source ? ` · ${c.source}` : ''}</span>
            </span>
          </a>
          <SaveButton card={c} />
        </li>
      {/each}
    </ul>
  {:else}
    <EmptyState title="저장한 카드가 없어요" desc="카드의 북마크를 누르면 여기에 모여요">
      {#snippet icon()}
        <path d="M7 2.8h10a2 2 0 0 1 2 2v15.4a.8.8 0 0 1-1.25.66L12 16.9l-5.75 3.96A.8.8 0 0 1 5 20.2V4.8a2 2 0 0 1 2-2z" />
      {/snippet}
    </EmptyState>
  {/if}
</section>

<style>
  .list {
    list-style: none;
    margin: 0;
    padding: 4px 0;
  }

  .item {
    position: relative;
    display: flex;
    align-items: center;
    gap: 8px;
    padding-right: calc(var(--card-pad) - 4px);
  }

  .item + .item {
    box-shadow: inset 0 0.5px 0 var(--line);
  }

  .row {
    flex: 1;
    min-width: 0;
    display: flex;
    align-items: center;
    gap: 14px;
    min-height: 64px;
    padding: 14px 0 14px var(--card-pad);
  }

  .text {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  .title {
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

  .meta {
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
    font-size: 13px;
    color: var(--muted);
  }
</style>
