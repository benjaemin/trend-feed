import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import review  # noqa: E402

TASKS = """# 작업판

| ID | 제목 | 상태 |
|---|---|---|
| T01 | 프로젝트 뼈대 | 완료 |
| T02 | 피드 데이터 모델 | 할 일 |
"""


def test_parse_tasks_reads_rows():
    rows = review.parse_tasks(TASKS)
    assert [r["id"] for r in rows] == ["T01", "T02"]
    assert rows[0] == {"id": "T01", "title": "프로젝트 뼈대", "status": "완료"}


def test_render_shows_status_and_screens():
    rows = review.parse_tasks(TASKS)
    results = {"T01": "## 결과\n뼈대를 만들었다.\n\n![](shots/t01.png)\n"}
    html = review.render(rows, results, "")
    assert "T01" in html and "shots/t01.png" in html and "완료" in html
    assert 'src="docs/results/shots/t01.png"' in html


def test_render_lists_review_items():
    rows = review.parse_tasks(TASKS)
    html = review.render(rows, {}, "# 검토\n- [ ] Gemini 모델 이름 (임시값: gemini-2.0-flash)\n")
    assert "<li" in html and "Gemini 모델 이름" in html


def test_render_escapes():
    rows = [{"id": "T09", "title": "<script>x</script>", "status": "할 일"}]
    html = review.render(rows, {"T09": "<script>alert(1)</script>"}, "- [ ] <script>a</script>")
    assert "<script>" not in html
