// jsdom에 없는 브라우저 API를 테스트용으로 채운다.
// Svelte 전환(slide)은 Element.animate를 쓰므로, 바로 끝나는 가짜 애니메이션을 돌려준다.

if (!('animate' in Element.prototype)) {
  Object.defineProperty(Element.prototype, 'animate', {
    configurable: true,
    value() {
      const anim = {
        onfinish: null as null | (() => void),
        currentTime: 0,
        playState: 'finished',
        cancel() {},
        finished: Promise.resolve(),
      };
      queueMicrotask(() => anim.onfinish?.());
      return anim;
    },
  });
}

if (typeof window.matchMedia !== 'function') {
  window.matchMedia = (query: string) =>
    ({
      matches: false,
      media: query,
      onchange: null,
      addEventListener() {},
      removeEventListener() {},
      addListener() {},
      removeListener() {},
      dispatchEvent: () => false,
    }) as MediaQueryList;
}

if (!('scrollIntoView' in Element.prototype)) {
  Object.defineProperty(Element.prototype, 'scrollIntoView', {
    configurable: true,
    writable: true,
    value() {},
  });
}
