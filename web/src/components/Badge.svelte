<script lang="ts">
  // 작은 글자 배지. "지난 글"(backfill) 등에 쓴다.
  let { label, tone = 'gray' }: { label: string; tone?: 'gray' | 'blue' } = $props();
</script>

<span class="badge {tone}">{label}</span>

<style>
  .badge {
    display: inline-flex;
    align-items: center;
    flex: none;
    height: 20px;
    padding: 0 6px;
    border-radius: 6px;
    font-size: 12px;
    font-weight: 600;
    line-height: 1;
    letter-spacing: -0.01em;
    white-space: nowrap;
  }

  .gray {
    background: var(--chip-bg);
    color: var(--sub);
  }

  .blue {
    background: var(--blue-soft);
    color: var(--blue);
  }
</style>
