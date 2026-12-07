<script lang="ts">
  // 로딩 중 카드 모양 자리. 움직임 줄이기 설정이면 반짝임을 멈춘다.
  let { cards = 3 }: { cards?: number } = $props();
</script>

<div class="skeleton" role="status" aria-busy="true" aria-label="불러오는 중">
  {#each Array(cards) as _, i (i)}
    <!-- 실제 섹션 카드와 같은 짜임: 섹션 제목 줄, (첫 카드) 큰 이미지와 제목, 아래로 썸네일 달린 줄 -->
    <div class="card sk-card">
      <div class="bar w30 h20"></div>
      {#if i === 0}
        <div class="block mt16"></div>
        <div class="bar w90 h22 mt14"></div>
        <div class="bar w60 h22 mt8"></div>
        <div class="bar w40 h14 mt14"></div>
      {/if}
      {#each Array(i === 0 ? 1 : 2) as _r, j (j)}
        <div class="row mt20">
          <div class="lines">
            <div class="bar w100 h18"></div>
            <div class="bar w70 h18 mt8"></div>
            <div class="bar w40 h14 mt12"></div>
          </div>
          <div class="thumb"></div>
        </div>
      {/each}
    </div>
  {/each}
</div>

<style>
  .skeleton {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .bar,
  .block,
  .thumb {
    position: relative;
    overflow: hidden;
    background: var(--skeleton);
    border-radius: 8px;
  }

  .block {
    aspect-ratio: 16 / 10;
    border-radius: var(--radius-img);
  }

  .row {
    display: flex;
    align-items: flex-start;
    gap: 14px;
  }

  .lines {
    flex: 1;
    min-width: 0;
  }

  .thumb {
    flex: none;
    width: 72px;
    height: 72px;
    border-radius: var(--radius-sm);
  }

  .bar::after,
  .block::after,
  .thumb::after {
    content: '';
    position: absolute;
    inset: 0;
    transform: translateX(-100%);
    background: linear-gradient(90deg, transparent, var(--skeleton-shine), transparent);
    animation: shimmer 1.4s ease-in-out infinite;
  }

  @keyframes shimmer {
    to {
      transform: translateX(100%);
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .bar::after,
    .block::after,
    .thumb::after {
      animation: none;
      display: none;
    }
  }

  .w30 { width: 30%; }
  .w40 { width: 40%; }
  .w60 { width: 60%; }
  .w70 { width: 70%; }
  .w90 { width: 90%; }
  .w100 { width: 100%; }
  .h14 { height: 14px; }
  .h18 { height: 18px; }
  .h20 { height: 20px; }
  .h22 { height: 22px; }
  .mt8 { margin-top: 8px; }
  .mt12 { margin-top: 12px; }
  .mt14 { margin-top: 14px; }
  .mt16 { margin-top: 16px; }
  .mt20 { margin-top: 20px; }
</style>
