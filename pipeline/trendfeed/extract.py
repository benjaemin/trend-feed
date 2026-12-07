"""원문 본문에서 카드 글을 뽑는다(LLM 없이). 2026-12-07부터 키 없는 경로가 기본이다.

- extract_blocks: 원문 HTML -> [(종류, 글)]. 종류는 p(문단) / head(소제목) / item(목록) / quote(인용) / title(h1).
  trafilatura로 본문만 뽑고, 없거나 실패하면 <p>·<h2>·<li>를 훑는 단순 규칙으로 대신한다.
- split_sentences: 한국어 문장 나누기. '다.' '요.' 뒤에서 나누고 소수점(2.1조)·약어(U.S.)에서는 안 나눈다.
- news_summary / changed_sentence: 뉴스 카드(ai, app_update)의 앞 문장 2~3개와 '무엇이 바뀌었나'.
- story_fields: 도입 사례 카드의 리드·문제·기술·결과. 단서 낱말로 문장을 고르고, 못 찾으면 비워 둔다.
- pm_points: PM 글의 요점 3개(요약 목록 > 소제목 > 핵심 문장).
- app_one_liner: 앱스토어 설명에서 한 줄 소개.
단어 목록은 2026-12-07 실제 원문으로 맞춘 임시값이다.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from trendfeed.models import clean_text

Block = tuple[str, str]

# ---------- 본문 뽑기 ----------

_BLOCK_TAGS = {"p": "p", "head": "head", "item": "item", "quote": "quote"}


def _from_trafilatura(html: str) -> list[Block] | None:
    try:
        import trafilatura
    except ImportError:  # 설치가 안 된 환경에서도 돈다(단순 규칙으로 대신)
        return None
    try:
        xml = trafilatura.extract(html, output_format="xml", include_comments=False, include_tables=False,
                                  favor_precision=True)
    except Exception:  # noqa: BLE001
        return None
    if not xml:
        return None
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return None
    main = root.find("main")
    if main is None:
        return None
    out: list[Block] = []

    def walk(el, in_quote=False, in_dl=False):
        for child in el:
            tag = child.tag
            if tag == "list":
                walk(child, in_quote, in_dl=child.get("rend") == "dl")
                continue
            if tag == "quote":
                walk(child, True, in_dl)
                continue
            if tag == "item":
                if not in_dl:
                    text = clean_text(" ".join(child.itertext()))
                    if text:
                        out.append(("item", text))
                continue
            if tag in ("p", "head"):
                text = clean_text(" ".join(child.itertext()))
                if not text:
                    continue
                kind = "quote" if in_quote else _BLOCK_TAGS[tag]
                if tag == "head" and child.get("rend") == "h1":
                    kind = "title"
                out.append((kind, text))
                continue
            walk(child, in_quote, in_dl)

    walk(main)
    return out or None


_SCRIPT_RE = re.compile(r"<(script|style|noscript|nav|header|footer|aside|form)\b.*?</\1>", re.I | re.S)
_SIMPLE_RE = re.compile(r"<(p|h[1-4]|li)\b[^>]*>(.*?)</\1>", re.I | re.S)


def _from_tags(html: str) -> list[Block]:
    """trafilatura가 없거나 실패했을 때: 머리·꼬리·메뉴를 지우고 <p>·<h2~4>·<li>를 순서대로 모은다."""
    body = _SCRIPT_RE.sub(" ", html or "")
    m = re.search(r"<article\b.*?</article>", body, re.I | re.S)
    if m:
        body = m.group(0)
    out: list[Block] = []
    for tag, inner in _SIMPLE_RE.findall(body):
        text = clean_text(inner)
        if not text:
            continue
        tag = tag.lower()
        kind = "p" if tag == "p" else "item" if tag == "li" else "title" if tag == "h1" else "head"
        out.append((kind, text))
    return out


_HEADP_RE = re.compile(r"<(p|h[2-4])\b[^>]*>(.*?)</\1>", re.I | re.S)
_SCRIPT_ONLY_RE = re.compile(r"<(script|style|noscript)\b.*?</\1>", re.I | re.S)
_PREFIX_LEN = 15


def _merge_heads(blocks: list[Block], html: str) -> list[Block]:
    """trafilatura는 블로그 소제목(h2~h4)을 자주 버린다. 원문에서 본문 문단 사이에 있는 소제목만 다시 끼운다.
    첫 본문 문단 앞(제목·메뉴)과 마지막 본문 문단 뒤(사이드바)의 소제목은 버린다."""
    if any(k == "head" for k, _ in blocks):
        return blocks
    out: list[Block] = []
    bi, pending, started = 0, [], False
    for tag, inner in _HEADP_RE.findall(_SCRIPT_ONLY_RE.sub(" ", html)):
        text = clean_text(inner)
        if not text:
            continue
        if tag.lower() != "p":
            if started:
                pending.append(("head", text))
            continue
        j = next((j for j in range(bi, min(bi + 6, len(blocks)))
                  if len(blocks[j][1]) >= 4 and text.startswith(blocks[j][1][:_PREFIX_LEN])), None)
        if j is None:
            continue
        out.extend(blocks[bi:j])
        out.extend(pending)
        out.append(blocks[j])
        pending, bi, started = [], j + 1, True
    out.extend(blocks[bi:])
    return out if started else blocks


def extract_blocks(html: str) -> list[Block]:
    if not html:
        return []
    blocks = _from_trafilatura(html)
    if blocks:
        return _merge_heads(blocks, html)
    return _from_tags(html)


def blocks_from_text(text: str) -> list[Block]:
    """원문을 못 받았을 때 피드 요약을 문단 하나로 쓴다."""
    text = clean_text(text or "")
    return [("p", text)] if text else []


# ---------- 문장 ----------

# '다. ' '요. ' '). ' '%. ' 처럼 한글·닫는 괄호 뒤 마침표, 또는 마침표 뒤 닫는 따옴표에서 나눈다.
# 앞이 숫자(2.1조, 2026. 12.)나 로마자(U.S., Inc.)면 안 나눈다.
_SPLIT_RE = re.compile(r"(?:(?<=[가-힣)\]%][.!?])|(?<=[가-힣][.!?][\"”’'\)]))\s+")
_LEADING_TAG_RE = re.compile(r"^(?:\s*(?:\[[^\]]{1,20}\]|【[^】]{1,20}】|\((?:[가-힣]{1,6}=[^)]{1,15})\)))+\s*")
_PREFIX_RE = re.compile(r"^(?:요약|한줄 ?요약|TL;DR)\s*[:：]\s*", re.I)
_PHOTO_RE = re.compile(r"[\[(]\s*(?:사진|그래픽|자료|이미지|출처|영상)\s*[=:][^\])]*[\])]")


def clean_sentence(s: str) -> str:
    s = clean_text(s or "")
    s = _PHOTO_RE.sub(" ", s)
    s = _LEADING_TAG_RE.sub("", s)
    s = _PREFIX_RE.sub("", s)
    return re.sub(r"\s+", " ", s).strip()


def split_sentences(text: str) -> list[str]:
    out: list[str] = []
    for line in (text or "").splitlines():
        line = clean_text(line)
        if line:
            out.extend(p.strip() for p in _SPLIT_RE.split(line) if p.strip())
    return out


_NOISE_RE = re.compile(
    r"(?:^|\s)[가-힣]{2,4}\s?(?:기자|특파원|객원기자|에디터)(?:\s|$|=)"   # 바이라인
    r"|[\w.+-]+@[\w-]+\.[\w.]+"                                          # 이메일
    r"|ⓒ|©|저작권|무단\s?전재|재배포|all rights reserved|copyright"
    r"|구독하기|구독 신청|뉴스레터|좋아요|기사\s?제보|제보하기|더\s?읽어\s?보기|관련\s?기사|많이 본|공유하기"
    r"|^(?:입력|수정|등록|발행|업데이트|등록일|작성일)\s*[:：]?\s*\d"
    r"|^\d{4}[.\-/]\s?\d{1,2}[.\-/]\s?\d{1,2}"
    r"|[▶☞➡]|^■|^※"
    r"|^\[?(?:사진|그래픽|자료사진|이미지)\s*[=:]",
    re.I,
)
_END_RE = re.compile(r"(?:[.!?][\"”’'\)]?|[다요죠][\"”’'\)]?)$")
_HANGUL_RE = re.compile(r"[가-힣]")
_QUOTE_ONLY_RE = re.compile(r"^[\"“'‘].*[\"”'’][.]?$")
SENT_MIN, SENT_MAX = 15, 230


def is_noise(s: str) -> bool:
    return bool(_NOISE_RE.search(s or ""))


# 앞뒤 글을 가리키기만 하는 문장("아래와 같습니다", "이렇게 이어집니다")은 혼자 읽으면 뜻이 없다
_DANGLING_RE = re.compile(r"(?:다음과 같|아래와 같|이렇게 이어|이렇습니다|살펴보겠습니다|알아보겠습니다|소개하겠습니다)[^.]{0,8}[.]?$")


def is_good_sentence(s: str) -> bool:
    """카드에 넣을 만한 문장: 한국어, 알맞은 길이, 문장 끝맺음, 잡음 아님, 질문 아님, 앞뒤를 가리키기만 하지 않음."""
    if not s or not (SENT_MIN <= len(s) <= SENT_MAX):
        return False
    if _DANGLING_RE.search(s):
        return False
    if not _HANGUL_RE.search(s) or is_noise(s) or not _END_RE.search(s):
        return False
    return not s.rstrip("\"”’' ").endswith("?")


def sentences(blocks: list[Block], kinds=("p",), quote_ok: bool = False) -> list[str]:
    """블록에서 좋은 문장만 순서대로. quote_ok=False면 따옴표로만 된 인용 문장은 뺀다."""
    out: list[str] = []
    seen: set[str] = set()
    for kind, text in blocks:
        if kind not in kinds:
            continue
        for raw in split_sentences(text):
            s = clean_sentence(raw)
            if not is_good_sentence(s) or s in seen:
                continue
            if not quote_ok and _QUOTE_ONLY_RE.match(s):
                continue
            seen.add(s)
            out.append(s)
    return out


_TOKEN_RE = re.compile(r"[0-9a-z가-힣]+")


def _tokens(s: str) -> set[str]:
    return {t for t in _TOKEN_RE.findall((s or "").lower()) if len(t) > 1}


def _same_as_title(s: str, title: str) -> bool:
    a, b = _tokens(s), _tokens(title)
    return bool(a and b) and len(a & b) / len(a | b) >= 0.7


# ---------- 제목 ----------

_TITLE_TAG_RE = re.compile(r"^(?:\s*\[[^\]]{1,15}\]\s*)+|\s*\[[^\]]{1,12}\]\s*$")


def clean_title(title: str, source: str = "") -> str:
    """앞뒤의 [단독]·[인터뷰]·[현장+] 같은 말머리와 끝의 ' - 매체명'·' | 매체명'을 뗀다.
    다 떼면 비는 제목은 그대로 둔다."""
    t = clean_text(title or "")
    stripped = _TITLE_TAG_RE.sub("", t).strip()
    src = clean_text(source or "")
    if src:
        for sep in (" - ", " | ", " :: ", " — "):
            if stripped.endswith(sep + src):
                stripped = stripped[: -len(sep + src)].strip()
    return stripped or t


# ---------- 뉴스 카드 ----------

NEWS_SENTENCES = 3
NEWS_MAX_CHARS = 250
_TOPIC_SHIFT = ("한편", "이와 별개로", "앞서", "아울러")


def news_summary(blocks: list[Block], title: str = "", n: int = NEWS_SENTENCES,
                 max_chars: int = NEWS_MAX_CHARS) -> list[str]:
    """앞 문장 2~3개(합쳐 max_chars 안). 제목을 되풀이하는 문장은 건너뛰고, '한편'으로 화제가 바뀌면 멈춘다."""
    out: list[str] = []
    total = 0
    for s in sentences(blocks):
        if _same_as_title(s, title):
            continue
        if out and s.startswith(_TOPIC_SHIFT):
            break
        if out and total + len(s) > max_chars:
            break
        out.append(s)
        total += len(s)
        if len(out) >= n:
            break
    return out


_CHANGE_STRONG = ("추가", "출시", "개편", "업데이트", "선보", "선봬", "새로", "새 기능", "바뀌", "바꿨", "바꾼다",
                  "탑재", "신설", "도입한다", "도입했")
_CHANGE_WEAK = ("도입", "지원", "가능", "기능", "연동", "확대", "적용", "제공", "개선", "강화")
# 지난 일을 설명하는 배경 문장은 '바뀐 점'이 아니다
_BACKGROUND = ("이후", "지난해", "그동안", "기존", "앞서", "당시", "누적", "년 전")
CHANGE_MIN = 2


def _score(s: str, words) -> int:
    return sum(1 for w in words if w in s)


def _change_score(s: str) -> int:
    return 2 * _score(s, _CHANGE_STRONG) + _score(s, _CHANGE_WEAK) - 2 * _score(s, _BACKGROUND)


def changed_sentence(blocks: list[Block], exclude=(), window: int = 12) -> str | None:
    """앞쪽 문장 중 바뀐 점을 가장 잘 말하는 문장. 기능 낱말 점수가 CHANGE_MIN 이상인 것 중 가장 높은 문장
    (같으면 앞 문장). 요약에 쓴 문장은 빼고, 마땅한 문장이 없으면 None."""
    best, best_score = None, CHANGE_MIN - 1
    for s in sentences(blocks)[:window]:
        if s in exclude:
            continue
        sc = _change_score(s)
        if sc > best_score:
            best, best_score = s, sc
    return best


# ---------- 도입 사례 ----------

_AI_CUES = ("AI", "LLM", "에이전트", "모델", "머신러닝", "딥러닝", "GPT", "생성형", "자동화", "인공지능", "RAG",
            "프롬프트", "챗봇", "Agent", "MCP")
_DOING_CUES = ("도입", "적용", "구축", "만들", "만든", "개발", "활용", "운영", "설계", "소개", "공유")
_INTRO_CUES = ("이 글에서는", "이 글은", "이번 글에서는", "이 발표에서는", "이 세션에서는", "소개합니다", "공유합니다",
               "소개하려", "이야기해 보려", "정리했습니다")
_PROBLEM_CUES = ("문제", "어려움", "어려웠", "어렵", "불편", "비효율", "병목", "반복", "수작업", "수동", "오래 걸",
                 "시간이 걸", "놓치", "한계", "부족", "번거", "힘들", "까다", "해야 했", "묻히", "늘어나는데")
_TECH_CUES = ("도입", "적용", "구축", "LLM", "에이전트", "모델", "RAG", "프롬프트", "파이프라인", "아키텍처", "설계",
              "그래프", "검색", "리랭킹", "임베딩", "자동화", "학습", "파인튜닝", "MCP", "API", "멀티", "구조", "분류")
_RESULT_CUES = ("그 결과", "결과적으로", "결과,", "개선", "절감", "단축", "줄였", "줄어", "줄일", "높였", "높아", "향상", "증가", "감소",
                "늘었", "빨라", "성과", "효과", "만족", "확보", "달성")
_NUMBER_RE = re.compile(r"\d")
_UNIT_RE = re.compile(r"\d[\d,.]*\s?(?:%|배|시간|분|초|건|명|개|원|일|퍼센트|p)")
STORY_WINDOW = 250     # 결과는 긴 글 뒤쪽(150문장 넘어)에도 나오므로 넉넉히
PROBLEM_WINDOW = 25    # 문제는 글 앞쪽에서만 찾는다
TECH_WINDOW = 100      # 기술은 글 앞·중간에서 찾는다(숫자 결과 문장은 빼고)
LEAD_MAX = 220
LEAD_SHORT = 80        # 리드 첫 문장이 이보다 짧을 때만 다음 문장을 붙인다
_DONE_RE = re.compile(r"(?:만들었|구축했|도입했|적용했|설계했|분리했|바꾸었|바꿨|변경했|개발했|붙였|나눴|나누었|구성했|활용했|학습시켰)")
_PREDICATE_END_RE = re.compile(r"[다요죠][.!]?[\"”’'\)]?$")
_SOLVES_RE = re.compile(r"(?:문제를|문제도|한계를)\s?(?:\S+\s)?(?:푸는|풀어|해결하는|해결합니다|해결했|극복)")
_LATIN_RE = re.compile(r"[A-Za-z][A-Za-z0-9]{2,}")


def company_from(source: str, title: str = "", via: str | None = None) -> str:
    """도입 사례의 회사 이름. 구글 뉴스 글은 제목 주어(첫 쉼표 앞), 기술블로그는 출처에서 '테크'·'기술블로그'를 뗀다."""
    if via:
        subject = clean_text(title).split(",", 1)[0].strip()
        if subject and len(subject) <= 20:
            return subject
    name = re.sub(r"\s*(?:테크|기술\s?블로그|엔지니어링|기술블로그|D2|tech)$", "", source or "", flags=re.I).strip()
    return name or source


def _best(cands: list[str], cues, used: set[str], bonus=None, min_cues: int = 1) -> str | None:
    """단서 낱말이 min_cues개 이상인 문장 중 (단서 수 + 보너스)가 가장 큰 문장. 같으면 앞 문장."""
    best, best_score = None, 0
    for s in cands:
        if s in used:
            continue
        cue = _score(s, cues)
        if cue < min_cues:
            continue
        sc = cue + (bonus(s) if bonus else 0)
        if sc > best_score:
            best, best_score = s, sc
    return best


def _is_intro(s: str) -> bool:
    return bool(_score(s, _INTRO_CUES))


def story_fields(blocks: list[Block], title: str = "") -> dict:
    """{lead, problem, tech, result}. 고를 문장이 없으면 그 칸은 None(지어내지 않는다).
    lead: 'AI로 무엇을 했는지' 말하는 소개 문장(이 글에서는 ~). problem·tech·result: 단서 낱말로 고르고,
    결과는 숫자(%, 배, 시간)가 있는 문장을 앞세운다. 글 소개 문장은 문제·기술·결과로 쓰지 않는다."""
    # 목록(item)은 목차·발표 대상인 경우가 많고 여러 줄이 한 덩어리로 붙어 문장이 아니라 뺀다
    # 서술어로 끝나는 문장만 쓴다('~세 가지 한계.' 같은 소제목 조각은 뺀다)
    cands = [s for s in sentences(blocks, kinds=("p", "quote"))[:STORY_WINDOW]
             if not _same_as_title(s, title) and _PREDICATE_END_RE.search(s)]
    out: dict = {"lead": None, "problem": None, "tech": None, "result": None}
    if not cands:
        return out

    def lead_score(s: str) -> int:
        ai = _score(s, _AI_CUES)
        return (3 if _is_intro(s) else 0) + 2 + min(_score(s, _DOING_CUES), 2) if ai else 0

    i_lead = max(range(len(cands)), key=lambda i: (lead_score(cands[i]), -i))
    if lead_score(cands[i_lead]) == 0:
        i_lead = 0
    lead = [cands[i_lead]]
    nxt = cands[i_lead + 1] if i_lead + 1 < len(cands) else None
    if nxt and len(lead[0]) < LEAD_SHORT and _score(nxt, _AI_CUES) and len(lead[0]) + len(nxt) <= LEAD_MAX:
        lead.append(nxt)
    out["lead"] = " ".join(lead)
    used: set[str] = set(lead) | {s for s in cands if _is_intro(s)}

    # '이 문제를 푸는 ~입니다'처럼 해법을 말하는 문장은 문제 칸에 넣지 않는다
    out["problem"] = _best([x for x in cands[:PROBLEM_WINDOW] if not _SOLVES_RE.search(x)], _PROBLEM_CUES, used)
    if out["problem"]:
        used.add(out["problem"])
    looks_result = {x for x in cands if _UNIT_RE.search(x) and _score(x, _RESULT_CUES)}
    out["tech"] = _best(cands[:TECH_WINDOW], _TECH_CUES, used | looks_result, min_cues=2,
                        bonus=lambda s: (2 if _DONE_RE.search(s) else 0) + (1 if _LATIN_RE.search(s) else 0))
    if out["tech"]:
        used.add(out["tech"])
    # 결과: 결과 낱말이 있어야 하고, 숫자 단위(%·배·시간)가 있으면 크게 앞세운다.
    # 숫자 없이 낱말 하나뿐이면 고르지 않는다(지어내기보다 비워 둔다).
    out["result"] = _best(cands, _RESULT_CUES, used,
                          bonus=lambda s: 3 if _UNIT_RE.search(s) else 1 if _NUMBER_RE.search(s) else 0)
    if out["result"] and _score(out["result"], _RESULT_CUES) < 2 and not _NUMBER_RE.search(out["result"]):
        out["result"] = None
    return out


# ---------- PM 글 ----------

_GENERIC_HEADS = ("들어가며", "마치며", "맺으며", "결론", "참고", "목차", "관련 글", "관련글", "함께 보면", "부록",
                  "references", "글쓴이", "소개", "발표 대상", "발표 내용")
_PM_CUES = ("이 글", "핵심", "중요", "필요", "먼저", "결국", "따라서", "그래서", "즉", "바꿔", "해야", "이유",
            "판단", "방식", "기준")
POINT_MAX = 120
_LIST_SKIP = ("목차", "대상", "참고", "관련 글", "관련글", "이런 분", "추천", "함께 보면", "출처", "링크")
_ORDINAL_RE = re.compile(r"^(?:첫째|둘째|셋째|넷째|다섯째|\d{1,2}[.)]|STEP\s?\d+[.:]?|\d+단계[.:]?)[,.:]?\s*", re.I)
POINTS = 3


def _point_ok(t: str) -> bool:
    return 8 <= len(t) <= POINT_MAX and bool(_HANGUL_RE.search(t)) and not is_noise(t)


def pm_points(blocks: list[Block], title: str = "") -> list[str]:
    """요점 3개: 요약·핵심 목록(2개 이상) > 소제목(2개 이상) > 핵심 문장(단서 낱말 점수, 원문 순서)."""
    # 1) 목록: 같은 목록에 이어진 item 묶음
    runs: list[list[str]] = []
    prev, prev_text = None, ""
    for kind, text in blocks:
        if kind == "item":
            if prev != "item":
                runs.append([])
                if any(w in prev_text for w in _LIST_SKIP):  # 목차·발표 대상·참고 목록은 요점이 아니다
                    runs[-1] = None
            t = clean_sentence(text)
            if runs[-1] is not None and _point_ok(t):
                runs[-1].append(t)
        else:
            prev_text = text
        prev = kind
    runs = [r for r in runs if r is not None]
    for run in runs:
        if len(run) >= 2 and sum(len(t) for t in run) / len(run) >= 8:
            return run[:POINTS]
    # 2) 소제목
    heads = [clean_sentence(t) for k, t in blocks if k == "head"]
    heads = [h for h in heads if _point_ok(h) and not h.lower().startswith(_GENERIC_HEADS)
             and not _same_as_title(h, title) and not h.rstrip(" ?").endswith(("까", "나")) and "?" not in h]
    ordinal = [h for h in heads if _ORDINAL_RE.match(h)]
    if len(ordinal) >= 2:  # '첫째, ~' '1. ~'처럼 번호 붙은 소제목이 글의 요점인 경우가 많다
        return [_ORDINAL_RE.sub("", h) or h for h in ordinal[:POINTS]]
    if len(heads) >= 2:
        return heads[:POINTS]
    # 3) 핵심 문장
    cands = [s for s in sentences(blocks)[:20] if not _same_as_title(s, title)]
    ranked = sorted(range(len(cands)), key=lambda i: (-_score(cands[i], _PM_CUES), i))[:POINTS]
    return [cands[i] for i in sorted(ranked)]


# ---------- 신규 앱 한 줄 ----------

_EMOJI_RE = re.compile("[\U0001F000-\U0001FFFF☀-➿⬀-⯿️‍★☆✔✓♥♡❤✨]")
_APP_TAG_RE = re.compile(r"[\[(]\s*(?:NEW|new|New|신규|업데이트|공지|이벤트|EVENT|Event)\s*!?[\])]|^NEW!?\s")
_APP_PROMO = ("이벤트", "할인", "쿠폰", "다운로드", "사전예약", "사전 예약", "혜택", "문의", "고객센터", "http", "www.",
              "@", "접근 권한", "접근권한", "선택적 접근", "필수 접근", "약관", "개인정보", "리뷰", "별점", "출시 기념")
_APP_GREETING_RE = re.compile(r"(?:을|를)\s?소개합니다|환영합니다|안녕하세요|반갑습니다")
ONE_LINER_MAX = 60
ONE_LINER_MIN_LEN = 10


def _cut(s: str, n: int) -> str:
    if len(s) <= n:
        return s
    cut = s[:n]
    sp = cut.rfind(" ")
    if sp >= n // 2:
        cut = cut[:sp]
    return cut.rstrip(" ,·-–—:;") + "…"


def app_one_liner(description: str) -> str | None:
    """앱스토어 설명의 첫 '쓸 만한' 문장. (NEW)·이모지·★ 같은 꾸밈과 홍보·권한 안내 줄은 건너뛰고 60자 안으로 자른다."""
    for line in (description or "").splitlines():
        line = _APP_TAG_RE.sub(" ", _EMOJI_RE.sub(" ", line))
        for raw in split_sentences(line):
            s = re.sub(r"\s+", " ", raw).strip(" -–—·:;")
            if len(s) < ONE_LINER_MIN_LEN or not _HANGUL_RE.search(s) or any(p in s for p in _APP_PROMO):
                continue
            if len(s) < 25 and _APP_GREETING_RE.search(s):  # "피클을 소개합니다." 같은 인사
                continue
            return _cut(s, ONE_LINER_MAX)
    return None
