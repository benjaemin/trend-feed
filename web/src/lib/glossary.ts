// 용어 사전과 글 속 용어 찾기(설계 2026-12-07 "웹").
// 규칙: 긴 용어 먼저. 영어로 시작·끝나는 쪽은 단어 경계(앞뒤가 영문·숫자가 아님).
// 한글로 시작하면 앞 글자가 한글 음절이 아닐 때만 시작한다. 한글로 끝나면 뒤에 조사가 붙어도 된다.
// 카드마다 같은 용어는 처음 한 번만 밑줄을 긋는다(markTexts가 카드의 글 칸들을 한꺼번에 본다).
import defaultGlossary from './glossary.json';

export type GlossaryCat =
  | '조직·직급'
  | '일하는 방식'
  | '전략·성과'
  | '돈·투자'
  | '지표'
  | '회의 말투'
  | '직군'
  | '기획'
  | '개발'
  | 'AI';

export interface GlossaryEntry {
  term: string;
  aliases?: string[];
  cat: GlossaryCat | string;
  def: string;
  example: string;
  parts?: { title: string; items: string[] };
  related?: string[];
}

/** 글 조각. term이 있으면 그 용어(사전의 대표 이름)로 밑줄을 긋는다. */
export interface Piece {
  text: string;
  term?: string;
}

interface Needle {
  low: string; // 소문자로 바꾼 찾을 말
  term: string; // 대표 용어
  asciiStart: boolean;
  asciiEnd: boolean;
  hangulStart: boolean;
}

export interface Matcher {
  byFirst: Map<string, Needle[]>; // 첫 글자(소문자)별, 긴 것부터
}

/**
 * 흔한 낱말과 겹치는 용어는 같은 글 칸에 단서 낱말이 있을 때만 긋는다(사전 내용은 그대로 둔다).
 * 예: '리만 가설'의 가설, '회고록'의 회고, 코인 '토큰', 책 '챕터', 과자 '쿠키'.
 * 리소스·디테일·니즈·인사이트·레퍼런스는 뉴스에 나와도 회의 말투 뜻 그대로라 늘 긋는다.
 */
export const CONTEXT_CUES: Record<string, RegExp> = {
  가설: /검증|실험|지표|사용자|고객|제품|기획|프로덕트|A\/B|PO|PM/,
  시드: /투자|라운드|유치|스타트업|시리즈|VC|벤처/,
  쿠키: /브라우저|웹|사이트|로그인|세션|광고|추적|개인정보|동의|서드파티|제3자/,
  챕터: /스쿼드|트라이브|길드|조직|직군|개발자/,
  토큰: /AI|LLM|GPT|모델|에이전트|컨텍스트|프롬프트|생성형|입력|출력|챗봇|추론|API|사용량/,
  회고: /스프린트|회의|미팅|팀|프로젝트|KPT|레트로|돌아보|포스트모템/,
  모니터링: /서버|장애|에러|오류|로그|대시보드|알림|지표|트래픽|시스템|배포/,
};

const ASCII = /[A-Za-z0-9]/;
const SYLLABLE = /[가-힣]/;

export function createMatcher(entries: GlossaryEntry[]): Matcher {
  const needles: Needle[] = [];
  for (const e of entries) {
    if (!e?.term?.trim()) continue;
    for (const raw of [e.term, ...(e.aliases ?? [])]) {
      const s = (raw ?? '').trim();
      if (!s) continue;
      needles.push({
        low: s.toLowerCase(),
        term: e.term,
        asciiStart: ASCII.test(s[0]),
        asciiEnd: ASCII.test(s[s.length - 1]),
        hangulStart: SYLLABLE.test(s[0]),
      });
    }
  }
  needles.sort((a, b) => b.low.length - a.low.length);
  const byFirst = new Map<string, Needle[]>();
  for (const n of needles) {
    const k = n.low[0];
    const list = byFirst.get(k);
    if (list) list.push(n);
    else byFirst.set(k, [n]);
  }
  return { byFirst };
}

function startsOk(n: Needle, prev: string | undefined): boolean {
  if (prev === undefined) return true;
  if (n.asciiStart) return !ASCII.test(prev);
  if (n.hangulStart) return !SYLLABLE.test(prev);
  return true;
}

function endsOk(n: Needle, next: string | undefined): boolean {
  if (next === undefined || !n.asciiEnd) return true;
  return !ASCII.test(next);
}

/** i에서 시작하는 가장 긴 용어. 없으면 undefined. */
function matchAt(text: string, low: string, i: number, m: Matcher): Needle | undefined {
  const cands = m.byFirst.get(low[i]);
  if (!cands) return undefined;
  for (const n of cands) {
    if (low.startsWith(n.low, i) && startsOk(n, text[i - 1]) && endsOk(n, text[i + n.low.length])) return n;
  }
  return undefined;
}

/** 글 하나를 조각으로 나눈다. used에 있는 용어는 다시 긋지 않고, 긋는 용어는 used에 넣는다. */
export function segment(text: string, used: Set<string>, m: Matcher = activeMatcher()): Piece[] {
  const out: Piece[] = [];
  if (!text) return out;
  const low = text.toLowerCase();
  // toLowerCase로 길이가 바뀌는 글자(드묾)가 있으면 위치가 어긋나므로 긋지 않는다
  if (low.length !== text.length) return [{ text }];
  let plain = '';
  let i = 0;
  while (i < text.length) {
    const n = matchAt(text, low, i, m);
    if (!n) {
      plain += text[i++];
      continue;
    }
    const seen = text.slice(i, i + n.low.length);
    const cue = CONTEXT_CUES[n.term];
    if (used.has(n.term) || (cue && !cue.test(text))) {
      plain += seen; // 이미 그었거나 단서가 없는 용어: 그 안에서 짧은 용어가 잡히지 않게 통째로 넘긴다
    } else {
      if (plain) out.push({ text: plain });
      plain = '';
      out.push({ text: seen, term: n.term });
      used.add(n.term);
    }
    i += n.low.length;
  }
  if (plain) out.push({ text: plain });
  return out;
}

/** 카드 하나의 글 칸들을 순서대로 나눈다. 같은 용어는 카드 안에서 처음 한 번만 긋는다. */
export function markTexts(texts: string[], m: Matcher = activeMatcher()): Piece[][] {
  const used = new Set<string>();
  return texts.map((t) => segment(t ?? '', used, m));
}

// ---------- 앱에서 쓰는 사전 ----------

let entries: GlossaryEntry[] = Array.isArray(defaultGlossary) ? (defaultGlossary as GlossaryEntry[]) : [];
let matcher: Matcher | null = null;

function activeMatcher(): Matcher {
  matcher ??= createMatcher(entries);
  return matcher;
}

/** 테스트용: 사전을 바꾼다. */
export function setGlossary(list: GlossaryEntry[]) {
  entries = list;
  matcher = null;
}

export const glossary = () => entries;

/** 용어나 다른 이름으로 찾는다(영어는 대소문자 무시). */
export function lookup(term: string, list: GlossaryEntry[] = entries): GlossaryEntry | undefined {
  const k = (term ?? '').trim().toLowerCase();
  if (!k) return undefined;
  return (
    list.find((e) => e.term?.toLowerCase() === k) ??
    list.find((e) => (e.aliases ?? []).some((a) => a.trim().toLowerCase() === k))
  );
}

/** 뜻의 첫 문장(공부 탭 목록용 짧은 설명). */
export function shortDef(def: string | undefined): string {
  const s = (def ?? '').trim();
  const m = s.match(/^.*?[.!?。](?=\s|$)/);
  return (m ? m[0] : s).replace(/[.!?。]$/, '');
}
