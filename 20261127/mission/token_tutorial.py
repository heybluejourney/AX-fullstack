"""
================================================================================
🎫 토큰(Token / JWT) 개념 설명 - 팀원용 교육 코드
================================================================================

이 파일은 FastAPI에서 JWT(JSON Web Token) 기반 인증이 무엇인지,
세션·쿠키와どう 다른지, 어떻게 발급·검증·사용하는지
팀원들이 쉽게 이해할 수 있도록 작성되었습니다.

실행 전:
    pip install pyjwt

실행: uvicorn token_tutorial:app --reload --port 8003
================================================================================
"""

from fastapi import FastAPI, Request, Response, HTTPException, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from datetime import datetime, timedelta, timezone
import jwt

app = FastAPI(title="Token Tutorial")

# 🔑 JWT 서명 키 (실서비스에서는 환경변수에서 불러오세요)
SECRET_KEY = "my-super-secret-key-change-me"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30


# ==============================================================================
# 1️⃣ 토큰이란? (입장 팔찌 비유)
# ==============================================================================
"""
🎫 입장 팔찌 비유

콘서트장에 입장할 때 직원(서버)이 신분증을 확인하고
손님(클라이언트)에게 '입장 팔찌'(토큰)를 채워줍니다.

그 이후 손님이 무대 앞, 굿즈샵, 화장실 등 어디를 가도
직원마다 신분증을 다시 확인할 필요 없이 팔찌만 보여주면 됩니다.
팔찌에 "이 손님은 유료 관람객이다" 라는 정보가 적혀 있기 때문입니다.

여기서:
- 손님        = 사용자 브라우저 / 모바일 앱
- 콘서트장    = FastAPI 서버 (보호된 API)
- 입장 팔찌   = JWT 토큰 (클라이언트가 저장하고 매 요청마다 전송)
- 팔찌 도장   = 서버의 SECRET_KEY (토큰 위조 방지)
- 팔찌 유효기간 = 토큰 만료 시간 (exp)
"""


# ==============================================================================
# 2️⃣ 세션 / 쿠키 / 토큰 비교
# ==============================================================================
"""
┌──────────────┬────────────────────┬────────────────────┬────────────────────┐
│ 구분         │ 세션 (Session)     │ 쿠키 (Cookie)      │ 토큰 (JWT)         │
├──────────────┼────────────────────┼────────────────────┼────────────────────┤
│ 저장 위치    │ 서버               │ 브라우저           │ 클라이언트         │
│ 서버 저장소  │ 필요 (메모리/Redis) │ 불필요             │ 불필요 ( stateless)│
│ 인증 방식    │ 세션 ID 조회       │ 쿠키 값 읽기       │ 토큰 서명 검증     │
│ 확장성       │ 서버 부하 있음     │ 낮음               │ 높음 (서버 무상태) │
│ 모바일 앱    │ 불편함             │ 불편함             │ 매우 적합          │
│ 예시         │ session_id=abc123  │ theme=dark         │ eyJhbGci...        │
└──────────────┴────────────────────┴────────────────────┴────────────────────┘

📝 JWT 토큰 구조 (세 부분, 점으로 구분):
  header.payload.signature
  1. header: 토큰 타입, 암호화 알고리즘
  2. payload: 사용자 정보 (claims) - 아이디, 역할, 만료시간 등
  3. signature: 서명 (위조 방지)

📄 예시 토큰:
  eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.   ← 헤더 (Base64)
  eyJzdWIiOiJoaW5nZ2QiLCJleHAiOjE3MzI2...  ← 페이로드 (Base64)
  SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c  ← 서명
"""


# ==============================================================================
# 3️⃣ JWT 토큰 발급 엔드포인트
# ==============================================================================
def create_access_token(data: dict, expires_delta: timedelta = None):
    """
    JWT 토큰을 생성하는 helper 함수.
    data 에 사용자 정보(claims)를 넣고, 만료 시간을 설정한 뒤
    SECRET_KEY 로 서명합니다.
    """
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


@app.get("/token/issue", response_class=HTMLResponse)
async def token_issue(response: Response):
    """
    로그인 성공 시 JWT 토큰을 발급하는 예제.
    클라이언트는 이 토큰을 저장했다가 매 요청 시 Authorization 헤더에 실어 보냅니다.
    """
    # 가상의 로그인 성공 사용자 정보
    token_data = {
        "sub": "honggd",        # subject (사용자 식별자)
        "name": "홍길동",
        "role": "user",
    }

    # 토큰 생성 (30분 만료)
    access_token = create_access_token(
        data=token_data,
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
    )

    # 응답 HTML에 토큰을 보여주고, 쿠키에도 저장 (선택 사항)
    response.set_cookie(
        key="access_token",
        value=access_token,
        max_age=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        httponly=True,
        secure=False,
        samesite="lax",
    )

    return f"""
    <h2>🎫 토큰 발급 완료</h2>
    <p>서버가 사용자 정보를 담은 JWT 토큰을 발급했습니다.</p>
    <h3>발급된 토큰:</h3>
    <pre style="background:#f4f4f4; padding:10px; border-radius:5px; word-break:break-all;">
{access_token}
    </pre>
    <p>이 토큰을 클라이언트가 저장했다가, 보호된 API 호출 시마다 Authorization 헤더에 실어 보냅니다.</p>
    <p>예: <code>Authorization: Bearer {access_token}</code></p>
    <br>
    <a href="/token/verify">토큰 검증하기</a> |
    <a href="/protected">보호된 페이지 접근하기</a> |
    <a href="/token/decode">토큰 내용 해독하기</a>
    """


# ==============================================================================
# 4️⃣ JWT 토큰 검증 엔드포인트 (Authorization 헤더 방식)
# ==============================================================================
def get_token_from_header(request: Request) -> str:
    """
    Authorization 헤더에서 Bearer 토큰을 추출합니다.
    헤더 형식: Authorization: Bearer <token>
    """
    auth_header = request.headers.get("authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        return None
    return auth_header.split(" ", 1)[1]


@app.get("/token/verify", response_class=HTMLResponse)
async def token_verify(request: Request):
    """
    클라이언트가 보낸 토큰을 검증하는 예제.
    서명은 SECRET_KEY 로 검증하고, 만료(exp) 시간도 확인합니다.
    """
    token = get_token_from_header(request)

    # 헤더에 토큰이 없으면 쿠키에서 가져오기 (데모 편의성)
    if not token:
        token = request.cookies.get("access_token")

    if not token:
        return """
        <h2>❌ 토큰 없음</h2>
        <p>Authorization 헤더 또는 쿠키에 토큰이 없습니다.</p>
        <a href="/token/issue">토큰 발급받기</a>
        """

    try:
        # 토큰 서명 + 만료 시간 검증
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return f"""
        <h2>✅ 토큰 검증 성공</h2>
        <p>서명 검증 통과 및 만료 시간이 지나지 않았습니다.</p>
        <h3>토큰Payload (사용자 정보):</h3>
        <pre style="background:#f4f4f4; padding:10px; border-radius:5px;">
{payload}
        </pre>
        <p>이 사용자는 보호된 API에 접근할 수 있습니다.</p>
        <a href="/protected">보호된 페이지 가기</a>
        """
    except jwt.ExpiredSignatureError:
        return """
        <h2>⏰ 토큰 만료</h2>
        <p>토큰의 유효 시간이 지났습니다. 다시 로그인하여 토큰을 발급받으세요.</p>
        <a href="/token/issue">새 토큰 발급받기</a>
        """
    except jwt.InvalidTokenError:
        return """
        <h2>🚫 토큰 검증 실패</h2>
        <p>토큰 서명이 유효하지 않거나 위조된 토큰입니다.</p>
        <a href="/token/issue">새 토큰 발급받기</a>
        """


# ==============================================================================
# 5️⃣ 토큰 내용 해독 (디버깅용)
# ==============================================================================
@app.get("/token/decode", response_class=HTMLResponse)
async def token_decode(request: Request):
    """
    토큰의 서명은 검증하지 않고 payload 만 해독해 보여줍니다.
    토큰 안에 어떤 정보가 담겨 있는지 교육용으로 보여주는 엔드포인트입니다.
    """
    token = request.cookies.get("access_token") or get_token_from_header(request)

    if not token:
        return """
        <h2>❌ 토큰 없음</h2>
        <p>토큰이 없습니다.</p>
        <a href="/token/issue">토큰 발급받기</a>
        """

    try:
        # verify_signature=False 로 서명 검증 없이 디코딩만 수행
        payload = jwt.decode(token, options={"verify_signature": False})
        return f"""
        <h2>🔍 토큰 내용 해독 (서명 미검증)</h2>
        <p>토큰 안에 담긴 정보(claims)입니다.</p>
        <pre style="background:#f4f4f4; padding:10px; border-radius:5px;">
{payload}
        </pre>
        <p>⚠️ 이 화면은 서명을 검증하지 않으므로, 위조된 토큰의 내용도 보여줄 수 있습니다.</p>
        <p>실제 인증에서는 반드시 /token/verify 처럼 서명을 검증해야 합니다.</p>
        <a href="/token/verify">토큰 검증하기</a>
        """
    except Exception as e:
        return f"<h2>❌ 해독 실패</h2><p>{str(e)}</p><a href='/token/issue'>토큰 발급받기</a>"


# ==============================================================================
# 6️⃣ 보호된 라우트 (의존성 주입으로 토큰 검증)
# ==============================================================================
def get_current_user(request: Request) -> dict:
    """
    FastAPI 의 Depends 에서 사용할 의존성 함수.
    요청에 유효한 토큰이 없으면 401 에러를 발생시킵니다.
    """
    token = get_token_from_header(request)
    if not token:
        token = request.cookies.get("access_token")

    if not token:
        raise HTTPException(status_code=401, detail="인증 토큰이 필요합니다")

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="토큰이 만료되었습니다")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="유효하지 않은 토큰입니다")


@app.get("/protected", response_class=HTMLResponse)
async def protected_page(current_user: dict = Depends(get_current_user)):
    """
    토큰이 없거나 유효하지 않으면 접근할 수 없는 보호된 페이지 예제.
    Depends(get_current_user) 가 토큰을 검증한 뒤 사용자 정보를 전달합니다.
    """
    return f"""
    <h2>🔐 보호된 페이지에 오신 것을 환영합니다</h2>
    <p>이 페이지는 유효한 JWT 토큰이 있어야만 접근할 수 있습니다.</p>
    <h3>인증된 사용자 정보:</h3>
    <ul>
        <li>아이디: {current_user.get('sub')}</li>
        <li>이름: {current_user.get('name')}</li>
        <li>역할: {current_user.get('role')}</li>
    </ul>
    <p>토큰이 없거나 만료되면 401 Unauthorized 에러가 발생합니다.</p>
    <br>
    <a href="/token/issue">새 토큰 발급받기</a> |
    <a href="/token/verify">토큰 검증하기</a>
    """


# ==============================================================================
# 7️⃣ 토큰 만료 / 갱신 (Refresh Token) 개념
# ==============================================================================
"""
🔄 액세스 토큰 & 리프레시 토큰

실제 서비스에서는 두 가지 토큰을 함께 사용합니다:

1. Access Token (단명한 토큰)
   - 유효 시간이 짧음 (예: 30분 ~ 몇 시간)
   - API 호출 시마다 Authorization 헤더에 실어 보냄
   - 탈취되더라도 피해가 제한적

2. Refresh Token (오래 가는 토큰)
   - 유효 시간이 김 (예: 2주 ~ 한 달)
   - 클라이언트는 이 토큰을 안전하게 저장 (HttpOnly 쿠키 등)
   - Access Token 이 만료되면 Refresh Token 으로 새로운 Access Token 을 발급받음

🔄 갱신 흐름:
  클라이언트 → Access Token 만료
  클라이언트 → Refresh Token 으로 /token/refresh 요청
  서버 → Refresh Token 검증 후 새 Access Token 발급
  서버 → 새 Access Token 반환
  클라이언트 → 새 Access Token 으로 API 호출
"""


# ==============================================================================
# 8️⃣ 중요 주의사항 (팀원과 공유)
# ==============================================================================
"""
⚠️ JWT 토큰 사용 시 체크리스트

1. secret_key 보안
   - JWT 서명에 사용하는 secret_key 는 절대 외부에 노출하면 안 됩니다.
   - 실서비스에서는 환경 변수나 비밀 관리 도구에서 불러오세요.
   - 예: SECRET_KEY = os.getenv("JWT_SECRET_KEY")

2. 토큰에 민감정보 저장 금지
   - JWT payload 는 Base64 인코딩만 되어 있어 누구나 해독할 수 있습니다.
   - 비밀번호, 주민번호, 신용카드 번호 등은 절대 토큰에 넣지 마세요.
   - 사용자 식별자(sub), 역할(role) 정도만 저장하는 것이 좋습니다.

3. 만료 시간(exp) 반드시 설정
   - 만료 시간이 없으면 토큰이 영구히 유효해져 탈취 시 위험합니다.
   - 적절한 만료 시간을 설정하고, 리프레시 토큰을 고려하세요.

4. HTTPS 사용
   - 토큰이 헤더/쿠키에 실려 전달되므로, 반드시 HTTPS 를 사용해야 도청을 방지할 수 있습니다.

5. 토큰 폐기 (Revocation) 어려움
   - JWT 는 stateless 이므로 서버에서 쉽게 무효화할 수 없습니다.
   - 토큰을 즉시 무효화해야 한다면 블랙리스트(DB/Redis) 를 추가로 구현해야 합니다.

6. 쿠키 저장 시 보안 옵션
   - httponly=True: 자바스크립트 접근 불가 (XSS 방지)
   - secure=True: HTTPS 에서만 전송
   - samesite="lax" 또는 "strict": CSRF 보호
"""

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8003)


