/** 아이폰 "동작 줄이기"가 켜져 있으면 true. */
export function reducedMotion(): boolean {
  return typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
}

/** 전환 시간. 동작 줄이기면 0. */
export const ms = (duration: number) => (reducedMotion() ? 0 : duration);

/** scrollIntoView·scrollTo의 behavior 값. */
export const scrollBehavior = (): ScrollBehavior => (reducedMotion() ? 'auto' : 'smooth');
