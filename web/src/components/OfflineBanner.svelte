<script lang="ts">
  // 연결이 끊기면 위에 작은 알약으로 알린다. 안전 영역 아래에 떠 있어 레이아웃을 밀지 않는다.
  import { slide } from 'svelte/transition';
  import { ms } from '../lib/motion';

  let offline = $state(typeof navigator !== 'undefined' && navigator.onLine === false);

  $effect(() => {
    const on = () => (offline = false);
    const off = () => (offline = true);
    window.addEventListener('online', on);
    window.addEventListener('offline', off);
    return () => {
      window.removeEventListener('online', on);
      window.removeEventListener('offline', off);
    };
  });
</script>

{#if offline}
  <div class="wrap" role="status" transition:slide={{ duration: ms(200) }}>
    <p class="pill">
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M3 3l18 18M8.5 8.9A10 10 0 0 0 3 12.3m18 0a10 10 0 0 0-4.2-2.7M12 18.2h.01M8.4 15.1a5 5 0 0 1 5.3-1" />
      </svg>
      오프라인 · 저장된 피드를 보고 있어요
    </p>
  </div>
{/if}

<style>
  /* 화면 맨 위 흐름 안에 둔다(안전 영역은 main 패딩이 이미 처리). 제목을 가리지 않고, 섹션 바로가기 sticky와 겹치지 않는다. */
  .wrap {
    display: flex;
    justify-content: center;
    padding: 8px var(--page-x) 0;
  }

  .pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    max-width: 100%;
    padding: 8px 14px;
    border-radius: 999px;
    background: var(--text);
    color: var(--card);
    font-size: 13px;
    font-weight: 600;
    line-height: 1.3;
    
  }

  svg {
    flex: none;
    width: 16px;
    height: 16px;
    fill: none;
    stroke: currentColor;
    stroke-width: 2;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
</style>
