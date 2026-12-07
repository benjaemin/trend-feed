// 용어 설명 시트(화면에 하나). 글 속 밑줄 용어, 공부 탭 목록, 시트 안 관련 용어 칩이 openTerm을 부른다.
import { writable } from 'svelte/store';
import { markTermSeen } from './store';

/** 지금 열린 용어(사전의 대표 이름). 닫혀 있으면 null. */
export const sheetTerm = writable<string | null>(null);

/** 시트를 열고(이미 열려 있으면 그 용어로 바꾸고) "만난 용어"로 남긴다. */
export function openTerm(term: string) {
  sheetTerm.set(term);
  markTermSeen(term);
}

export function closeTerm() {
  sheetTerm.set(null);
}
