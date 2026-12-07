// 데이터 계약 (plan "데이터 계약" 절). 파이프라인 출력과 같은 모양이다.
// 실제 출력은 Gemini가 없을 때 선택 필드(why, terms 등)를 빼기도 하므로 모두 optional로 둔다.

export type SectionId = 'reading' | 'ai' | 'app_update' | 'new_apps' | 'adoption' | 'pm';

/** 오늘의 읽을거리 분야 */
export type Track = '기획' | 'AI' | '개발';

export interface Term {
  term: string;
  desc: string;
}

export interface Card {
  id: string; // sha1(url)[:12]
  section: SectionId;
  title: string;
  url: string;
  source: string;
  published: string | null; // ISO
  image: string | null;
  tags: string[];
  summary?: string[];
  why?: string;
  terms?: Term[];
  changed?: string;
  tech?: string;
  domain?: string;
  rank?: number;
  icon?: string | null;
  one_liner?: string;
  why_hot?: string;
  trend?: string; // 신규 앱을 고른 이유: "새로 나온 앱", "순위 새로 진입", "N계단 상승"
  genre?: string; // 앱스토어 장르(한국어)
  company?: string;
  problem?: string;
  result?: string;
  lead?: string;
  author?: string;
  org?: string;
  points?: string[];
  // reading(오늘의 읽을거리): basic = 기초 목록, fresh = 그날 새 설명형 글
  kind?: 'basic' | 'fresh';
  track?: Track | string;
  topic?: string;
  topic_no?: number; // 분야 안 주제 순번(기초)
  topic_total?: number; // 분야 주제 수(기초)
  learn?: string; // "이 글에서 알게 되는 것"(기초)
  backfill?: boolean;
}

export interface TryToday {
  name: string;
  icon: string | null;
  reason: string;
  link: string;
  card_id: string;
}

export interface Section {
  id: SectionId;
  title: string;
  cards: Card[];
}

export interface DailyFeed {
  date: string; // YYYY-MM-DD (KST)
  generated_at: string; // ISO
  try_today: TryToday | null;
  sections: Section[];
}

export interface IndexEntry {
  id: string;
  date: string;
  section: SectionId;
  title: string;
  source: string;
  tags: string[];
  text: string; // 요약을 합친 검색용 문자열
}

export const SECTION_TITLES: Record<SectionId, string> = {
  ai: 'AI 트렌드',
  app_update: '앱 새 기능',
  new_apps: '요즘 뜨는 신규 앱',
  adoption: '국내 AI 도입 사례',
  pm: 'PM 실무',
  reading: '오늘의 읽을거리', // 피드에서는 맨 위(오늘 써볼 것 다음)지만 보관함 칩에서는 맨 뒤
};
