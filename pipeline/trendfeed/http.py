import requests

HTTP_TIMEOUT = 10
USER_AGENT = "trend-feed-bot/1.0 (personal use)"


def describe_error(e: Exception) -> str:
    """로그용 한 줄: 예외 클래스와 HTTP 상태만. 메시지(URL·키가 섞일 수 있다)는 쓰지 않는다."""
    status = getattr(getattr(e, "response", None), "status_code", None)
    return type(e).__name__ + (f" HTTP {status}" if status else "")


def get_session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT})
    return s
