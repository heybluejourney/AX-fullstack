# 풀스택 흐름 데모 (1교시)

화면(HTML+JS) → FastAPI → SQLite → 화면, 그리고 로그인 · AI 추천 · CORS가 붙은 모습을 보여 주는 최소 데모.
설명은 [docs/1_fullstack_flow.md](../docs/1_fullstack_flow.md).

## 실행
```bash
# 터미널 1 — 서버
cd demo_fullstack/backend
source ../../.venv/bin/activate        # 키트의 가상환경
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```
```bash
# 터미널 2 — 화면
cd demo_fullstack/frontend
python3 -m http.server 5500
```
→ http://localhost:5500 · 실습 계정 `demo` / `demo1234` · 서버 문서 http://127.0.0.1:8000/docs

- AI 추천은 `.env`에 `ANTHROPIC_API_KEY`가 없으면 예시 응답으로 동작한다.
  실제 Claude로 부르려면 `pip install -r requirements-ai.txt` 후 키를 넣고 서버를 다시 켠다.
- DB를 처음 상태로 되돌리려면 서버를 끄고 `backend/cafe.db`를 지운다.

## 파일 지도
```
frontend/
  index.html, app.js          ① 화면: 버튼 → fetch → 결과 그리기, 요청 기록
backend/app/
  main.py                     조립 + ⑥ CORS
  routers/                    ② 요청 받기 (menus, auth, orders, ai)
  deps.py                     ⑦ 토큰 → 누구인지
  services/                   ③ 규칙 (auth_service, order_service, ai_service → ⑧ Claude)
  repositories/               ④ SQL (menu_repo, order_repo, user_repo)
  db.py                       ⑤ SQLite 표 만들기 · 예시 데이터
```
서버 터미널의 `[2 Router] … [4 Repository] …` 로그가 요청이 지나간 파일 순서다.
