"""
================================================================================
⚠️ XSS (Cross-Site Scripting) 개념 설명 - 팀원용 교육 코드
================================================================================

이 파일은 XSS가 무엇인지, 어떻게 발생하는지, 어떻게 방어하는지
팀원들이 쉽게 이해할 수 있도록 작성되었습니다.

실행: uvicorn xss_tutorial:app --reload --port 8004
================================================================================
"""

from fastapi import FastAPI, Request, Response
from fastapi.responses import HTMLResponse
import html

app = FastAPI(title="XSS Tutorial")


# ==============================================================================
# 1️⃣ XSS란? (거울 속 악성 코드 비유)
# ==============================================================================
"""
🪞 거울 속 악성 코드 비유

사용자가 게시판에 댓글을 남깁니다.
악의적인 사용자는 댓글에 자바스크립트 코드를 숨겨서 남깁니다.

다른 사용자가 그 댓글을 보면,
브라우저가 그 코드를 그대로 실행합니다.

이때:
- 공격자 댓글 = 악성 스크립트 (<script>alert('해킹!</script>)
- 브라우저   = 코드를 의심 없이 실행하는 거울
- 피해자     - 댓글을 본 일반 사용자

💡 XSS는 "사이트 간 스크립트"의 줄임말로,
공격자가 웹 페이지에 악성 스크립트를 주입하여
다른 사용자의 브라우저에서 실행시키는 공격입니다.
"""


# ==============================================================================
# 2️⃣ XSS의 3가지 유형
# ==============================================================================
"""
┌─────────────┬──────────────────────────────┬──────────────────────────────┐
│ 유형        │ 발생 경로                    │ 예시                         │
├─────────────┼──────────────────────────────┼──────────────────────────────┤
│ 반사형      │ 사용자 입력 → 바로 화면에 출력   │ 검색 결과 URL에 스크립트   │
│ (Reflected) │ (요청 매개변수 등)             │ 포함                         │
├─────────────┼──────────────────────────────┼──────────────────────────────┤
│ 저장형      │ 사용자 입력 → 서버 DB에 저장   │ 게시판 댓글, 프로필 소개     │
│ (Stored)    │ → 다른 사용자가 조회 시 출력   │ 등에 스크립트 포함         │
├─────────────┼──────────────────────────────┼──────────────────────────────┤
│ DOM 기반    │ 자바스크립트가 클라이언트 측   │ location.hash 등을 처리할  │
│             │ 에서 unsafe 하게 DOM 조작      │ 때 스크립트 실행           │
└─────────────┴──────────────────────────────┴──────────────────────────────┘

🎯 XSS로 할 수 있는 것:
- 쿠키/세션 토큰 훔치기 (document.cookie)
- 사용자 대신 동작 수행 (계정 설정 변경, 결제 등)
- 피싱 페이지로 리디렉트
- 웹사이트 위변조 (defacement)
"""


# ==============================================================================
# 3️⃣ 취약 엔드포인트: 반사형 XSS (Reflected XSS)
# ==============================================================================
# ⚠️ 이 엔드포인트는 의도적으로 취약하게 작성되었습니다.
# 사용자 입력을 아무 처리 없이 화면에 그대로 출력합니다.
@app.get("/xss/reflected", response_class=HTMLResponse)
async def xss_reflected(request: Request):
    """
    반사형 XSS 데모 (취약 버전).
    
    URL 예시:
      /xss/reflected?name=<script>alert('XSS!')</script>
    
    name 매개변수를 HTML 인코딩 없이 그대로 화면에 출력하므로,
    악성 스크립트가 브라우저에서 실행됩니다.
    """
    name = request.query_params.get("name", "게스트")

    # ❌ 취약점: 사용자 입력을 HTML 인코딩 없이 그대로 삽입
    return f"""
    <h2>🔍 반사형 XSS 데모 (취약)</h2>
    <p>안녕하세요, {name}님!</p>
    <p>⚠️ 위의 name 값에 스크립트가 포함되어 있으면 실행됩니다.</p>
    <br>
    <a href="/xss/reflected?name=일반사용자">안전한 입력 테스트</a> |
    <a href="/xss/reflected?name=%3Cscript%3Ealert(%27XSS%27)%3C/script%3E">악성 스크립트 테스트 (위험)</a>
    """


# ==============================================================================
# 4️⃣ 취약 엔드포인트: 저장형 XSS (Stored XSS)
# ==============================================================================
# ⚠️ 이 엔드포인트는 의도적으로 취약하게 작성되었습니다.
# 댓글을 메모리에 저장하고, 조회 시 아무 처리 없이 출력합니다.

# 메모리 기반 댓글 저장소 (교육용, 서버 재시작 시 삭제)
stored_comments = []


@app.get("/xss/stored", response_class=HTMLResponse)
async def xss_stored_form():
    """
    저장형 XSS 데모 - 댓글 작성 폼 (취약 버전).
    
    사용자가 댓글을 작성하면 stored_comments 리스트에 저장되고,
    다른 사용자가 이 페이지를 조회할 때 그대로 출력됩니다.
    """
    return """
    <h2>💾 저장형 XSS 데모 (취약)</h2>
    <p>아래 폼에 댓글을 작성해보세요.</p>
    <form action="/xss/stored/save" method="post">
        <textarea name="comment" rows="4" cols="50" placeholder="댓글을 입력하세요"></textarea><br><br>
        <button type="submit">댓글 저장</button>
    </form>
    <br>
    <a href="/xss/stored/view">저장된 댓글 보기</a>
    """


@app.post("/xss/stored/save", response_class=HTMLResponse)
async def xss_stored_save(request: Request):
    """
    댓글 저장 처리 (취약 버전).
    
    ❌ 취약점: 사용자 입력을 검증/인코딩 없이 그대로 저장합니다.
    """
    form = await request.form()
    comment = form.get("comment", "")

    # 그대로 저장 (사니타이징 없음)
    stored_comments.append(comment)

    return """
    <h2>✅ 댓글 저장 완료</h2>
    <p>댓글이 저장되었습니다.</p>
    <a href="/xss/stored/view">저장된 댓글 보기</a> |
    <a href="/xss/stored">다시 작성하기</a>
    """


@app.get("/xss/stored/view", response_class=HTMLResponse)
async def xss_stored_view():
    """
    저장된 댓글 조회 (취약 버전).
    
    ❌ 취약점: 저장된 댓글을 HTML 인코딩 없이 그대로 출력하므로,
    이전에 저장된 악성 스크립트가 모든 방문자의 브라우저에서 실행됩니다.
    """
    comments_html = ""
    for c in stored_comments:
        # ❌ 취약점: 인코딩 없이そのまま 삽입
        comments_html += f"<div style='border:1px solid #ccc; padding:10px; margin:5px;'>{c}</div>"

    if not comments_html:
        comments_html = "<p>저장된 댓글이 없습니다.</p>"

    return f"""
    <h2>💬 저장된 댓글 목록 (취약)</h2>
    {comments_html}
    <br>
    <p>⚠️ 위 댓글에 <script> 태그가 포함되어 있다면 실행됩니다.</p>
    <a href="/xss/stored">댓글 작성하기</a>
    """


# ==============================================================================
# 5️⃣ 안전한 엔드포인트: 반사형 XSS 방어 (HTML 인코딩)
# ==============================================================================
# ✅ 이 엔드포인트는 html.escape() 를 사용하여 XSS를 방어합니다.
@app.get("/xss/safe/reflected", response_class=HTMLResponse)
async def xss_safe_reflected(request: Request):
    """
    반사형 XSS 데모 (안전 버전).
    
    html.escape() 를 사용하여 사용자 입력을 HTML 엔티티로 인코딩하므로,
    <script> 태그 등이 일반 텍스트로 출력되어 실행되지 않습니다.
    """
    name = request.query_params.get("name", "게스트")

    # ✅ 방어: 사용자 입력을 HTML 인코딩
    safe_name = html.escape(name, quote=True)

    return f"""
    <h2>🔒 반사형 XSS 데모 (안전)</h2>
    <p>안녕하세요, {safe_name}님!</p>
    <p>✅ 위의 name 값은 HTML 인코딩되어 스크립트가 실행되지 않습니다.</p>
    <br>
    <a href="/xss/safe/reflected?name=일반사용자">안전한 입력 테스트</a> |
    <a href="/xss/safe/reflected?name=%3Cscript%3Ealert(%27XSS%27)%3C/script%3E">악성 스크립트 입력 테스트 (차단됨)</a>
    """


# ==============================================================================
# 6️⃣ 안전한 엔드포인트: 저장형 XSS 방어 (HTML 인코딩)
# ==============================================================================
# ✅ 이 엔드포인트는 html.escape() 를 사용하여 XSS를 방어합니다.
safe_stored_comments = []


@app.get("/xss/safe/stored", response_class=HTMLResponse)
async def xss_safe_stored_form():
    """
    저장형 XSS 데모 - 댓글 작성 폼 (안전 버전).
    """
    return """
    <h2>💾 저장형 XSS 데모 (안전)</h2>
    <p>아래 폼에 댓글을 작성해보세요.</p>
    <form action="/xss/safe/stored/save" method="post">
        <textarea name="comment" rows="4" cols="50" placeholder="댓글을 입력하세요"></textarea><br><br>
        <button type="submit">댓글 저장</button>
    </form>
    <br>
    <a href="/xss/safe/stored/view">저장된 댓글 보기</a>
    """


@app.post("/xss/safe/stored/save", response_class=HTMLResponse)
async def xss_safe_stored_save(request: Request):
    """
    댓글 저장 처리 (안전 버전).
    
    ✅ 방어: 사용자 입력을 html.escape() 로 인코딩하여 저장합니다.
    """
    form = await request.form()
    comment = form.get("comment", "")

    # ✅ 방어: HTML 인코딩하여 저장
    safe_comment = html.escape(comment, quote=True)
    safe_stored_comments.append(safe_comment)

    return """
    <h2>✅ 댓글 저장 완료</h2>
    <p>댓글이 안전하게 저장되었습니다.</p>
    <a href="/xss/safe/stored/view">저장된 댓글 보기</a> |
    <a href="/xss/safe/stored">다시 작성하기</a>
    """


@app.get("/xss/safe/stored/view", response_class=HTMLResponse)
async def xss_safe_stored_view():
    """
    저장된 댓글 조회 (안전 버전).
    
    ✅ 방어: 저장된 댓글이 이미 인코딩되어 있으므로 그대로 출력해도 안전합니다.
    """
    comments_html = ""
    for c in safe_stored_comments:
        # 이미 인코딩된 내용이므로 그대로 삽입해도 안전
        comments_html += f"<div style='border:1px solid #ccc; padding:10px; margin:5px;'>{c}</div>"

    if not comments_html:
        comments_html = "<p>저장된 댓글이 없습니다.</p>"

    return f"""
    <h2>💬 저장된 댓글 목록 (안전)</h2>
    {comments_html}
    <br>
    <p>✅ 위 댓글은 HTML 인코딩되어 있으므로 스크립트가 실행되지 않습니다.</p>
    <a href="/xss/safe/stored">댓글 작성하기</a>
    """


# ==============================================================================
# 7️⃣ 안전한 엔드포인트: 쿠키 보호 (httponly)
# ==============================================================================
# ✅ 이 엔드포인트는 httponly 쿠키를 설정하여 XSS로부터 쿠키를 보호합니다.
@app.get("/xss/safe/cookie", response_class=HTMLResponse)
async def xss_safe_cookie(response: Response):
    """
    XSS로부터 쿠키를 보호하는 데모.
    
    httponly=True 를 설정하면 자바스크립트(document.cookie)에서 쿠키를
    읽을 수 없어, XSS 공격으로 쿠키를 훔치는 것을 방지할 수 있습니다.
    """
    response.set_cookie(
        key="session_token",
        value="abc123-def456",
        max_age=3600,
        httponly=True,       # ✅ 자바스크립트 접근 차단 (XSS 방어)
        secure=False,         # 개발 중에는 False, 실서비스는 True
        samesite="lax",       # CSRF 보호
    )

    return """
    <h2>🍪 쿠키 보호 데모 (안전)</h2>
    <p>httponly=True 로 설정된 세션 쿠키가 브라우저에 저장되었습니다.</p>
    <p>✅ 자바스크립트에서 document.cookie 로 이 쿠키를 읽을 수 없습니다.</p>
    <br>
    <p>개발자도구 → Console 에서 <code>document.cookie</code> 를 입력해보세요.</p>
    <p>session_token 이 보이지 않으면 보호가 정상 동작하는 것입니다.</p>
    <a href="/xss/safe/cookie">쿠키 다시 설정하기</a>
    """


# ==============================================================================
# 8️⃣ XSS 방어 체크리스트 (팀원과 공유)
# ==============================================================================
"""
⚠️ XSS 방어 체크리스트

1. HTML 인코딩 (가장 중요)
   - 사용자 입력을 화면에 출력할 때 반드시 HTML 인코딩하세요.
   - Python: html.escape(text, quote=True)
   - Jinja2 템플릿: {{ 변수 | e }} 또는 {{ 변수 }} (자동 이스케이프 기본값)

2. 쿠키 보호
   - httponly=True: 자바스크립트에서 쿠키 접근 차단 (XSS 방어)
   - secure=True: HTTPS 에서만 전송
   - samesite="lax" 또는 "strict": CSRF 보호

3. Content Security Policy (CSP)
   - 신뢰할 수 없는 스크립트 실행을 브라우저 차원에서 차단
   - 예: Content-Security-Policy: default-src 'self'

4. 입력 검증 (Validation)
   - 사용자 입력의 길이, 형식, 허용 문자 등을 서버에서 검증
   - 블랙리스트보다 화이트리스트 방식 권장

5. 신뢰할 수 없는 데이터 출력 시 항상 인코딩
   - URL 파라미터, 폼 입력, DB에서 읽은 데이터, API 응답 등
   - 모든 출처를 신뢰하지 마세요.

6. innerHTML 사용 금지 (프론트엔드)
   - JavaScript에서 innerHTML 대신 textContent 사용
   - 사용자 입력을 DOM 에 삽입할 때 반드시 이스케이프
"""

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8004)



