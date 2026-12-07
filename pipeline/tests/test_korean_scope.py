"""한국어 출처 범위 규칙(2026-12-07 출처 교체). 실제 12-07 피드 제목으로 고정한다."""
import pytest

from trendfeed.classify import (
    has_hangul, is_adoption_news, is_ai_news, is_ai_topical, is_app_news, is_pm_topical, surfit_section,
)
from trendfeed.collect import FILTERS
from trendfeed.models import Item


def it(title, summary="", section="ai", **extra):
    return Item(section, "출처", title, "https://x/1", None, summary, extra)


# ---------- 한국어만 ----------

@pytest.mark.parametrize("title,ok", [
    ("ComexSoft debuts its neuro-symbolic AI in Korea after joining BSC AI Factory", False),
    ("From Deployment-Time 503s to Faster Istio xDS Updates", False),
    ("Show GN: Brello - 유저·기능별 AI API 비용 추적", True),
    ("클로드로 우리 팀 피그마 파일 해부하기", True),
    ("", False),
])
def test_has_hangul(title, ok):
    assert has_hangul(title) is ok


# ---------- ai: 한국어 제목이 AI 필터를 통과한다 ----------

@pytest.mark.parametrize("title", [
    "클로드, 주행 소음 분석만으로 차량 고장 원인 맞혀…“정비소도 같은 진단”",
    "이스트소프트, 설치형 AI 에이전트 '알비서' 베타 출시",
    "깃허브 코파일럿 퓨전, 코딩 에이전트 평가 1위…작업당 4.13달러",
    "앤트로픽, '페이블 5.2' 능가하는 미공개 모델 2개 공식 확인",
    "오픈AI, '4차원 푸앵카레 추측' 반증 주장…네이처 \"손꼽히는 수학 성과\"",
    "네트워크 장애 탐지·복구 AI로…HPE, 자율 운영 기술 고도화",
    "딥시크, AI 안전 문제로 고성능 모델의 오픈웨이트 공개 제한 방침",
    "퍼플렉시티, 자율 AI 해커 공격 차단…다른 기업 2곳은 침투당해",
])
def test_korean_ai_titles_pass_title_filter(title):
    assert FILTERS["ai"](it(title))


@pytest.mark.parametrize("title", [
    "덕산넵코어스, 지상군방위산업전서 항법·항재밍 14개 품목 전시",
    "파르나스호텔 해킹…식음 예약 고객 이름·전화번호 유출",
    "삼성 파운드리, 현대차 차량 칩 2나노 생산 논의",
])
def test_korean_non_ai_titles_fail_title_filter(title):
    assert not FILTERS["ai"](it(title))


@pytest.mark.parametrize("title", [
    "밴스 美 부통령 \"일론 머스크 빼곤 다 좌파 편향\"…AI 모델 편향·검열 정면 비판",
    "가죽 재킷 벗고 고개 숙인 젠슨 황…美 상원서 \"엔비디아 칩 중국 밀수\" 첫 공개 인정",
    "AI 암호 해독 공포에 비트코인 가격 하락·2년여 만에 최저…\"기존 암호화 안전하지 않다\"",
    "중국 스텝펀 등 AI 기업 2곳, 상하이 당서기 실각으로 IPO 중단",
    "뤼튼, 모간스탠리와 IPO 본궤도…매출 급증 뒤 적자확대 숙제",
    "\"벽과 침대가 흔들린다\"…AI 데이터센터 소음·환경 소송, 빅테크 전역으로 번진다",
    "국민의힘 \"AI 기본법 개정 반대...사실상 규제 강화\"",
    "'업무방해 혐의' AI 스타트업 대표, 무죄 확정",
    "AI 반도체 기대에 코스피 사상 최고치…외국인 순매수",
])
def test_korean_politics_stock_court_are_off_topic(title):
    assert not FILTERS["ai"](it(title))
    assert not is_ai_news(title, "AI 관련 기사다.")


# ---------- app_update: 한국어 IT 매체 ----------

@pytest.mark.parametrize("title", [
    "카카오톡, 친구탭 개편 업데이트",
    "유튜브 쇼핑, G마켓과 첫 오픈마켓 연동… 크리에이터 수수료는 ‘셀러’가 정한다",
    "오픈AI '닷츠', 올리브영·무신사 등 국내 8개사 연동...플러스 요금제 확대",
    "이스트소프트, 설치형 AI 에이전트 '알비서' 베타 출시",
    "KG파이낸셜 모빌카드, 대리운전 서비스 '모빌대리' 오픈",
])
def test_korean_app_feature_titles_pass(title):
    assert is_app_news(title)


@pytest.mark.parametrize("title", [
    "오픈AI·앤트로픽, AI로 암호 약점 발견…PQC 전환 가속 움직임",   # '오픈'이 오픈AI에 걸리면 안 된다
    "[주말에 뭐하지] '배그'·'리니지M' 등 장수 인기작 업데이트 풍성...겨울맞이 이벤트",
    "호요버스 '원신', 16일 7.3 버전 '그녀가 사랑한 세상' 업데이트",
    "카카오게임즈 '오딘: 발할라라이징', 신규 클래스 '듀얼슈터' 사전등록 개시",
    "얼라인, 에이플러스에셋 지분 22.52%…최대주주와 격차 7%p",
    "LG CNS, 2349억 규모 AI 모델 학습 인프라 사업 수주",
    "'업무방해 혐의' 함영주 하나금융 회장, 무죄 확정",
    "국민의힘 \"가상자산거래소 지분 20% 제한 반대...사실상 국유화 시도\"",
])
def test_korean_app_noise_is_rejected(title):
    assert not is_app_news(title)


# ---------- pm: 요즘IT·토스·무신사 제목 ----------

@pytest.mark.parametrize("title", [
    "초보 AX 담당자가 AI보다 먼저 봐야 할 것",
    "전방 배치 PM? 전방 배치 마케터? FDE의 진화",
    "비개발자의 클로드 코드 앱 개발, 그때보다 쉬워진 4가지",
    "AI 시대에도 여전히, 오프라인 UX",
    "AI 에이전트로 유튜브 댓글 추천 서비스 만들기(프롬프트와 하네스 차이)",
    "지표 뒤에 숨은 맥락을 한눈에: New20 Timeline Hub 만들기",
    "추천 후보는 많을수록 좋을까? TopK를 최적화해 전환율을 높인 방법",
    "코딩만 빨라졌다고요? 아뇨, 일하는 방식이 다 뜯어고쳐졌습니다.",
    "AI로 성과를 낸 회사는 무엇이 달랐을까, 앤트로픽이 인터뷰한 58곳",
])
def test_pm_titles_pass(title):
    assert is_pm_topical(title)


@pytest.mark.parametrize("title", [
    "쿠버네티스 자격증, 이번 사이버 위크에 장바구니에 담을 것은?",
    "외주로 만든 우리 쇼핑몰, PHP 취약점 뉴스에 해당될까?",
    "평균 CPU는 여유로운데, 커밋은 왜 느릴까?",
    "고객의 1초를 줄이기 위해, POS 결제 구조를 다시 설계하다",   # POS는 PO가 아니다
    "진짜 기업 앞에 서는 FDE 해커톤 ‘포워드톤’ 참가 모집",          # 행사 모집 글
    "서비스 개발에 집중할 수 있는 AI 플랫폼 만들기",
    "출시 취소 후 새로 나온 GPT-6.2 Astra, 무엇이 달라졌을까",
])
def test_pm_noise_fails(title):
    assert not is_pm_topical(title)


# ---------- 서핏: 카테고리로 ai / pm 한 곳에만 ----------

@pytest.mark.parametrize("title,cats,want", [
    ("쏘픽 PM이 AI 에이전트로 풀어 본 여섯 가지 문제", ["프로덕트 관리", "AI 활용"], "pm"),
    ("AI 에이전트에게 사람들은 어디까지 맡길까?", ["UX 리서치", "AI 트렌드"], "pm"),   # 둘 다면 pm
    ("피클이 쏘아 올린 AI 비서 경쟁", ["서비스 기획", "AI 트렌드"], "pm"),
    ("클로드로 우리 팀 피그마 파일 해부하기", ["UI/UX"], "pm"),
    ("앤트로픽·AWS·OpenAI는 FDE에게 무엇을 가르치나", ["AI 트렌드", "커리어"], "pm"),  # 커리어는 PM 제목일 때만
    ("디올이 테크 기업의 미래인 이유", ["기업가 정신", "커리어"], None),
    ("오픈웨이트 모델은 얼마나 뒤처져 있을까?", ["AI 트렌드"], "ai"),
    ("앤트로픽, 애플워치용 '클로드' 출시", ["프로덕트 소식"], "ai"),
    ("에이전트 하네스 비쥬얼 가이드", ["AI · 머신러닝"], "ai"),
    ("Claude 5분 프롬프트 캐시 vs GPT 30분 캐시", ["일반 개발", "AI 활용"], "ai"),  # 개발 글은 pm 아님
    ("1분 미만의 CI", ["인프라 · DevOps"], None),
    ("두나무-네이버파이낸셜, 합병 무산될까…김형년 부회장 사임", ["비즈니스 인사이트"], None),
    ("오픈AI, 기업가치 낮춰도 투자 유치 난항...앤트로픽 상장 여파", ["비즈니스 인사이트", "AI 트렌드"], None),
    ("은행이 굿즈에 이렇게까지 진심일 일인가요?", ["브랜드 디자인"], None),
])
def test_surfit_section(title, cats, want):
    assert surfit_section(title, cats) == want
    assert FILTERS["surfit_ai"](it(title, categories=cats)) is (want == "ai")
    assert FILTERS["surfit_pm"](it(title, categories=cats)) is (want == "pm")


# ---------- adoption: 구글 뉴스 검색 보충 ----------

@pytest.mark.parametrize("title", [
    "SK브로드밴드, ‘B world’ 전면 개편…AI 도입·업무 처리 시간 50% 단축",
    "NH농협은행, 기업뱅킹에 생성형 AI 도입",
    "더블유게임즈, 신작 제작부터 마케팅까지 생성형 AI 도입…캐주얼 누적 6500만 다운로드 기록",
    "신한은행, 투자상품 상담에 AI 도입…가입 후 음성 안내",
    "남부발전, 풍력설비 점검에 피지컬AI 도입… 로봇이 발전소 안전관리 맡는다",
])
def test_adoption_news_keeps_korean_company_cases(title):
    assert is_adoption_news(title)


@pytest.mark.parametrize("title", [
    "AI 도입 기업 절반 “청년·신규 채용 준다”",                               # 조사
    "기업 99.5%, 업무에 AI 도입···청년·신입 채용 위축 우려",                   # 조사
    "경총 \"AI 도입 기업, 청년·신입 채용 규모 축소 44% 응답\"",                # 조사(인용 속 쉼표)
    "식약처, 의약품 허가·심사에 AI 도입…2028년 전 분야 확대",                  # 정부
    "의정부시, AI 도입부터 대기업 협력까지…2026년 첨단산업 스케일업 성공적 마무리",
    "중기부, 소상공인 전용 AI 도입…지원 사업·상권 정보 안내",
    "가스안전公, 비파괴검사 판독에 AI 도입 추진",
    "창업진흥원, 2028년까지 창업지원 업무 전반에 AI 도입",
    "행안부·세계은행, 개발도상국 공무원에 공공 AI 도입 교육",
    "日 교토은행, 고객 면담 기록에 AI 도입…시간 50% 단축",                   # 해외
    "일본 다이이치라이프, 고객 의료정보 보호에 앤트로픽 AI 도입 추진",
    "ADNOC, 오픈AI·G42와 에너지 전 과정에 AI 도입",
    "3M·AWS, AI 협력 확대…직원 3만 명에 업무용 AI 도입",
    "中, 중소기업 AI 도입 추진...2028년 말까지 2만 개 이상 지원-Xinhua",
    "두산, AWS 클라우드 운영 역량 인증…AI 도입 전 과정 통합 지원",           # 공급사 홍보
    "스노우플레이크, MS 애저에 투자 확대…기업 AI 도입 지원",
    "삼정KPMG, 9일 콘텐츠 산업 세미나…AI 도입·새 회계기준 대응 논의",         # 행사
    "블랙록, 7주 만에 美주식 다시 '비중확대'…AI 도입 주목",                   # 주식
    "보령 미국 AI 기업에 지분 투자, AI 도입으로 글로벌 허가·규제 적극 대응",
    "패션기업 AI 도입, 직원 창의성에 어떤 영향 미칠까",
    "넷앱 “AI 도입 다음은 성과 검증…하이브리드·구독형으로 대응”",
    "AMD와 HPE, 고객의 AI 도입 및 엔터프라이즈 현대화 가속화",               # 해외(주어에 한글 한 글자뿐)
    "지역사회 보건센터, 환자 접근성 향상을 위해 Artera 음성 AI 도입",         # 해외 번역 기사
    "리니어리티, AI 에이전트 도입 위한 보안 실습 제공",                        # 공급사 홍보
])
def test_adoption_news_rejects_policy_surveys_foreign_and_vendors(title):
    assert not is_adoption_news(title)


def test_ai_topical_still_rejects_korean_substring_noise():
    assert not is_ai_topical("오픈마켓 수수료 개편")


# ---------- app_update: 구글 뉴스 앱 검색 보충(2026-12-07 실제 결과) ----------
from trendfeed.classify import is_app_feature_news  # noqa: E402


@pytest.mark.parametrize("title", [
    "카카오톡 \"모르는 사람 단톡방 초대에 거절 가능\"",
    "카카오톡, 6차 정기 업데이트⋯“PC에서도 대화 요약”",
    "토스증권, PC 버전 업데이트⋯“차트 화면 개편”",
    "오픈AI 챗GPT, 무료로 쓰는 세금 점검 기능 추가",
    "쿠팡이츠, ‘도착보장’ 전국 확대…1분만 늦어도 1000원 보상",
    "당근중고차 '계약금 안심송금' 출시",
    "플랜비보험, 홈페이지 첫 화면 개편 및 iOS 앱 업데이트",
])
def test_app_feature_news_keeps_app_feature_titles(title):
    assert is_app_feature_news(title)


@pytest.mark.parametrize("title", [
    "쿠팡, ‘와우카드’ 출시 3주년 기념 1억2000만원 규모 고객 감사 경품 행사",   # 행사
    "리벤스, 프리미엄 물티슈 ‘엔퍼스트’ 네이버 단독 출시",                       # 쇼핑 상품 출시
    "코렐, 블랙·화이트 디자인 '나키아' 출시…네이버 신상위크 첫선",
    "트와이스 지효, 독립 후 유튜브 채널 오픈..\"배움의 날들 살고 있어\"",       # 연예
    "토스트 얼마나 잘구우면…조회수 1000만 찍은 알바생에 500만원 쐈다",          # 토스 ≠ 토스트
    "기아 셀토스, 2026년 12월 출시 예정",                                         # 셀토스
    "[스테디Biz] 제주 당근 쪄서 화장품 만들었더니···1300만개 팔린 스킨푸드 '당근패드'",
    "블루 아카이브 개발진 25% 퇴사…업데이트 일정 조정",                          # 게임
    "“업데이트 ‘신들의전쟁’ 밑그림 띄운다” 스마게 로스트아크, 19일 ‘윈터쇼케이스’",
    "오픈AI, 성수동에 국내 첫 챗GPT 팝업스토어 오픈",                             # 팝업
    "iM증권, 美 주식 거래 서비스 개편…'하루 23시간 거래'",                        # 주식
    "카카오톡 먹통 3시간…메시지 전송 장애",                                       # 장애
    "네이버, 기업용 AI 'N클루' 2년 만에 접는다…사업 재편 속도",                   # 기능 낱말 없음
    "챗GPT 보안도 뚫리나…오픈AI, 암호체계 취약점 발견",                            # '오픈'은 오픈AI
    "배민, 라이더 축제 키운다…상생 행보 강화 속 현장 지원 시험대",
    "유튜브 8년 만에 정책 개편⋯'수익 창출 기준' 바뀐다",                           # 정책
    "유튜브, 100% AI 음원 구독 수익 정산 제외…보컬 모방 탐지 도입",                # 수익 정책
])
def test_app_feature_news_rejects_shopping_promo_games_and_noise(title):
    assert not is_app_feature_news(title)
