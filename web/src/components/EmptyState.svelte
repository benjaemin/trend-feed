<script lang="ts">
  import type { Snippet } from 'svelte';

  let {
    title,
    desc,
    icon,
    action,
  }: { title: string; desc: string; icon: Snippet; action?: Snippet } = $props();
</script>

<div class="card empty">
  <div class="badge" aria-hidden="true">
    <svg viewBox="0 0 24 24">{@render icon()}</svg>
  </div>
  <h2 class="title">{title}</h2>
  <p class="desc">{desc}</p>
  {#if action}
    <div class="action">{@render action()}</div>
  {/if}
</div>

<style>
  .empty {
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    padding: 44px 28px 40px;
  }

  .badge {
    width: 64px;
    height: 64px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    background: var(--blue-soft);
    color: var(--blue);
  }

  .badge svg {
    width: 30px;
    height: 30px;
    fill: currentColor;
  }

  .title {
    margin-top: 20px;
    font-size: 20px;
    font-weight: 700;
    line-height: 1.4;
    letter-spacing: -0.02em;
    text-wrap: balance;
  }

  .desc {
    margin-top: 8px;
    font-size: 15px;
    line-height: 1.6;
    color: var(--sub);
    text-wrap: balance;
  }

  .action {
    margin-top: 24px;
  }
</style>
