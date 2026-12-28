"""
================================================================================
🔐 세션(Session) 개념 설명 - 팀원용 교육 코드
================================================================================

이 파일은 FastAPI auth_sample 프로젝트에서 사용하는 '세션'이 무엇인지,
어떻게 동작하는지 팀원들이 쉽게 이해할 수 있도록 작성되었습니다.

실행: uvicorn session_tutorial:app --reload
================================================================================
"""

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from starlette.middleware.sessions import SessionMiddleware

app = FastAPI(title="Session Tutorial")

# SessionMiddleware 등록 (필수)
# secret_key: 세션 ID를 암호화하여 위조 방지 (실서비스는 환경변수 사용)
app.add_middleware(SessionMiddleware, secret_key="my-super-secret-key-change-me")


# ==============================================================================
# 1️⃣ 세션이란? (식당 비유)
# ==============================================================================
"""
🍽️ 식당 대기 번호표 비유

손님(브라우저)이 식당(서버)에 들어옵니다.
직원(서버)은 손님이 누구인지 기억해야 합니다.
그래서 손님이 입장할 때 '대기 번호표'(세션 ID)를 줍니다.
손님은 주문/계산할 때마다 이 번호표를 보여줍니다.
직원은 번호표만 보고 "아, 5번 손님이구나" 하고 정보를 찾아냅니다.

- 손님        = 사용자 브라우저
- 식당        = FastAPI 서버
- 대기 번호표 = Session ID (쿠키에 저장)
- 번호판 대장 = 서버 메모리(또는 Redis)에 저장된 세션 데이터
"""


# ==============================================================================
# 2️⃣ 왜 세션이 필요한가? (HTTP는 무상태)
# ==============================================================================
"""
HTTP 프로토콜은 Stateless(무상태)입니다.
요청마다 서버는 이전 요청을 전혀 기억하지 못합니다.

사용자가 로그인한 뒤 다음 페이지를 요청해도,
서버는 "이 사람이 방금 로그인한 사용자인가?"를 알 방법이 없습니다.

세션을 사용하면:
1. 로그인 시 서버가 사용자 정보를 세션에 저장
2. 브라우저는 세션 ID를 쿠키에 저장
3. 다음 요청 시 브라우저가 쿠키(세션 ID)를 서버에 전송
4. 서버는 세션 ID로 사용자 정보를 꺼내어 로그인 상태 확인
"""


# ==============================================================================
# 3️⃣ 세션 저장 / 조회 / 삭제 예제
# ==============================================================================
@app.get("/session/set", response_class=HTMLResponse)
async def session_set(request: Request):
    """
    세션에 사용자 정보를 저장하는 예제.
    로그인 성공 후 request.session["username"] = "아이디" 로 저장합니다.
    """
    request.session["username"] = "honggd"
    request.session["role"] = "user"
    request.session["login_time"] = "2026-11-27 10:00:00"

    return """
    <h2>✅ 세션 저장 완료</h2>
    <p>서버 세션에 아래 정보를 저장했습니다:</p>
    <ul>
        <li>username: honggd</li>
        <li>role: user</li>
        <li>login_time: 2026-11-27 10:00:00</li>
    </ul>
    <p>브라우저 개발자도구 → Application → Cookies 를 확인해보세요.</p>
    <a href="/session/get">세션 조회하기</a> |
    <a href="/session/clear">세션 삭제(로그아웃)하기</a>
    """


@app.get("/session/get", response_class=HTMLResponse)
async def session_get(request: Request):
    """
    세션에서 데이터를 읽는 예제.
    로그인 상태를 확인할 때 사용합니다.
    """
    username = request.session.get("username")
    role = request.session.get("role")

    if username is None:
        return """
        <h2>❌ 로그인되지 않음</h2>
        <p>세션에 사용자 정보가 없습니다.</p>
        <a href="/session/set">세션 저장(가상 로그인)하기</a>
        """

    return f"""
    <h2>✅ 세션 조회 성공</h2>
    <p>서버 세션에서 읽어온 정보:</p>
    <ul>
        <li>username: {username}</li>
        <li>role: {role}</li>
    </ul>
    <p>이 정보가 있으면 '로그인 상태'로 간주합니다.</p>
    <a href="/session/clear">세션 삭제(로그아웃)하기</a>
    """


@app.get("/session/clear", response_class=HTMLResponse)
async def session_clear(request: Request):
    """
    세션 전체 삭제 예제.
    로그아웃 시 request.session.clear() 를 호출합니다.
    """
    request.session.clear()

    return """
    <h2>🚪 세션 삭제 완료 (로그아웃)</h2>
    <p>서버에서 모든 세션 정보가 삭제되었습니다.</p>
    <p>이제 사용자는 다시 로그인해야 합니다.</p>
    <a href="/session/set">다시 세션 저장하기</a>
    """
