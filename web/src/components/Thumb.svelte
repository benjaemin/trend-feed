<script lang="ts" module>
  /** 같은 출처는 늘 같은 색이 되도록 이름에서 색상(0~359)을 뽑는다. */
  export function hueOf(name: string): number {
    let h = 0;
    for (const ch of name) h = (h * 31 + ch.codePointAt(0)!) % 3600;
    return h % 360;
  }

  export function initialOf(name: string): string {
    return (Array.from(name.trim())[0] ?? '·').toUpperCase();
  }
</script>

<script lang="ts">
  // 이미지 상자. 비율을 미리 잡아 화면이 튀지 않게 한다.
  // 이미지가 없거나 깨지면 상자 자체를 그리지 않아 글만 남는다(첫 글자 타일은 AI스러워서 뺐다).
  // 앱 아이콘(app)만 줄 정렬을 위해 무늬 없는 회색 상자를 남긴다.
  let {
    src,
    label,
    kind = 'row',
  }: { src: string | null | undefined; label: string; kind?: 'big' | 'row' | 'icon' | 'app' } = $props();

  let failed: string | null = $state(null);
  const show = $derived(!!src && src !== failed);
</script>

{#if show}
  <div class="thumb {kind}">
    <img
      {src}
      alt=""
      loading="lazy"
      decoding="async"
      referrerpolicy="no-referrer"
      onerror={() => (failed = src ?? null)}
    />
  </div>
{:else if kind === 'app'}
  <div class="thumb app ph-box" aria-hidden="true"></div>
{/if}

<style>
  .thumb {
    position: relative;
    flex: none;
    overflow: hidden;
    background: var(--skeleton);
  }

  .thumb::after {
    content: '';
    position: absolute;
    inset: 0;
    border-radius: inherit;
    box-shadow: inset 0 0 0 1px var(--img-line);
    pointer-events: none;
  }

  .big {
    width: 100%;
    aspect-ratio: 16 / 9;
    border-radius: var(--radius-img);
  }

  .row {
    width: 72px;
    height: 72px;
    border-radius: var(--radius-sm);
  }

  .icon {
    width: 48px;
    height: 48px;
    border-radius: var(--radius-sm);
  }

  /* 순위 목록 앱 아이콘 44px. 아이콘이 없으면 무늬 없는 회색 상자 */
  .app {
    width: 44px;
    height: 44px;
    border-radius: var(--radius-sm);
  }

  .app.ph-box {
    background: var(--skeleton);
  }

  img {
    display: block;
    width: 100%;
    height: 100%;
    object-fit: cover;
  }
</style>
