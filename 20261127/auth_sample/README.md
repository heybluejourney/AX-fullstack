pip install -r .\requirements.txt -> -r 패키지로 다 다운받겠다는 내용

# FastAPI 로그인 기초 예제 (DB 없이)

## 실행
```bash
pip install -r requirements.txt
uvicorn main:app --reload
```
http://127.0.0.1:8000 접속 → 관리자 계정 `admin / admin1234`

## 파일 구조
```
auth-easy/
├── main.py            앱 시작, 세션 설정, 라우터 등록
├── users.py           회원 저장소 (딕셔너리), 회원 추가·찾기
├── security.py        비밀번호 해시, 비밀번호 확인
├── templating.py      HTML 렌더링, 로그인 사용자 찾기
├── routers/
│   ├── home.py        /           홈
│   ├── auth.py        /signup     회원가입
│   │                  /login      로그인
│   │                  /logout     로그아웃
│   └── mypage.py      /mypage     마이페이지 (로그인 필요)
│                      /admin      회원 목록 (관리자만)
├── templates/         HTML 화면
│   ├── base.html      공통 메뉴
│   ├── home.html, signup.html, login.html, mypage.html, admin.html
└── static/style.css
```

## 읽는 순서 추천
1. `security.py` → 비밀번호를 어떻게 저장하나
2. `users.py` → 회원을 어디에 저장하나
3. `routers/auth.py` → 가입·로그인·로그아웃 흐름
4. `templating.py` → 로그인한 사람을 어떻게 알아내나
5. `routers/mypage.py` → 로그인한 사람만 들어오게 막기

## 핵심 원리
- **로그인** = `request.session["username"] = 아이디` (세션에 아이디 저장)
- **로그인 확인** = `request.session.get("username")` 이 있으면 로그인 상태
- **로그아웃** = `request.session.clear()` (세션 비우기)

## 알아둘 점
- 회원은 메모리에 저장되어 서버를 재시작하면 사라집니다.
- 이 예제는 배우기 쉽도록 단순한 `sha256` 해시를 씁니다. 실서비스에서는 `bcrypt` 같은 비밀번호 전용 해시를 사용합니다.

---
