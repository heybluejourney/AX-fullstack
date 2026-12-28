# 📚 Git Test - 일별 학습 내용 모음

이 저장소는 일별로 학습한 파이썬 프로그래밍 및 웹 서버 관련 실습 내용을 모아둔 곳입니다.

---

## 📅 학습 일정 요약

| 날짜 | 주제 | 주요 내용 | 폴더 |
|------|------|----------|------|
| **2026-11-26** | 파이썬 기초문법 & OOP 구조 | 던전 탈출 게임 (캡슐화, 상속, 오버라이딩, 다형성, 예외 처리) | [`20261126/`](./20261126) |
| **2026-11-27** | 웹 서버 & 네트워크 | DNS, HTTP/HTTPS, CDN, VPC, 웹서버(Nginx), WAS(FastAPI), DB(PostgreSQL), GET/POST | [`20261127/`](./20261127) |
| **2026-11-28** | 풀스택 서버 구조 & Claude Code 스킬 | FastAPI+SQLite 풀스택 데모, 서버 계층 구조(Router→Service→Repository→DB), CORS, 인증, Claude Code 스킬 | [`20261128/`](./20261128) |
| **2026-11-29** | SQLite3 데이터베이스 | db_sample.py (CRUD 실습), cafe_sample.sql (카페 DB 5개 테이블 스키마, PK/FK/CHECK/DEFAULT) | [`20261129/`](./20261129) |

---

## 📂 2026-11-26: 파이썬 기초문법 & OOP 구조

**폴더:** [`20261126/dungeon_escape/`](./20261126/dungeon_escape)

던전 탈출 게임을 통해 OOP의 4대 요소를 실습한 프로젝트입니다.

### 주요 개념
| OOP 개념 | 설명 | 적용 파일 |
|----------|------|----------|
| **캡슐화** | `__elixir`, `__gold`, `__items` 등 중요 데이터를 private로 감추고 프로퍼티/메서드로만 제어 | `characters/player.py`, `items/inventory.py` |
| **상속** | `Unit → Character → Warrior/Mage/Archer`, `Unit → Monster → Slime/Goblin/Boss` | `core/unit.py`, `characters/player.py`, `monsters/monster.py` |
| **오버라이딩** | `attack()`, `skill()`, `use()` 등을 자식 클래스에서 목적에 맞게 재정의 | 여러 모듈 |
| **다형성** | 객체 종류에 관계없이 동일한 인터페이스(`attack`, `use`)로 호출 | `game/battle.py` |
| **예외 처리** | 엘릭서 부족, 인벤토리 가득 참 등을 사용자 정의 예외로 처리 | `core/exceptions.py` |

### 실행 방법
```bash
cd 20261126/dungeon_escape
python main.py
```

### 상세 내용
[`20261126/README.md`](./20261126/README.md) 참고

---

## 🌐 2026-11-27: 웹 서버 & 네트워크 (GET/POST)

**폴더:** [`20261127/`](./20261127)

웹사이트에 접속하는 순간부터 화면이 뜨기까지의 네트워크 흐름과 서버 아키텍처를 학습한 날입니다.

### 학습 내용
- **네트워크 전체 흐름**: 브라우저 → DNS → 방화벽 → 웹서버 → WAS → DB
- **도메인 → IP 변환**: DNS 서버의 역할
- **HTTPS & 포트**: 443번 포트, 암호화 통신
- **CDN**: 정적 파일을 가까이에 캐시하는 배달 거점
- **VPC & 서브넷**: Public/Private 서브넷 구분, 보안 그룹
- **리버스 프록시**: 웹서버(Nginx)가 WAS(FastAPI)로 요청 전달
- **GET/POST**: HTTP 메서드를 통한 데이터 조회 및 전송

### 실습 코드
| 파일 | 설명 |
|------|------|
| [`diagram.py`](./20261127/diagram.py) | Mermaid로 웹 아키텍처 다이어그램 생성 |
| [`practice.py`](./20261127/practice.py) | 실습 코드 (기본 템플릿) |

### 상세 내용
[`20261127/README.md`](./20261127/README.md) 참고

---

## 🌐 2026-11-28: 풀스택 서버 구조 & Claude Code 스킬

**폴더:** [`20261128/`](./20261128)

### 1교시 — 풀스택 서버 구조 한눈에 보기

FastAPI + SQLite 기반의 풀스택 데모 프로젝트(`demo_fullstack/`)를 통해 화면 → 서버 → DB 전체 흐름을 학습했습니다.

| 단계 | 개념 | 파일 | 역할 |
|------|------|------|------|
| ① | 화면 | `frontend/index.html`, `app.js` | 버튼 클릭 → fetch(JSON) → 결과 그리기 |
| ② | Router | `routers/menus.py`, `auth.py`, `orders.py`, `ai.py` | 요청 받기 (엔드포인트 정의) |
| ⑦ | 인증 | `deps.py` | 토큰으로 로그인 확인 |
| ③ | Service | `services/order_service.py`, `auth_service.py` | 비즈니스 규칙 (메뉴 확인, 합계 계산 등) |
| ④ | Repository | `repositories/menu_repo.py`, `order_repo.py` | **SQL만 여기에 있음** |
| ⑤ | DB | `db.py` / `cafe.db` (SQLite) | 데이터 저장/조회 |
| ⑥ | CORS | `main.py` | 다른 포트 간 브라우저 요청 허가/차단 |
| ⑧ | AI | `services/ai_service.py` | Claude API 호출 (메뉴 추천) |

**요청 흐름 예시 (주문하기):**
```
주문 버튼 (app.js)
 → main.py (CORS 확인)
 → routers/orders.py (요청 받기)
 → deps.py (토큰으로 로그인 확인)
 → services/order_service.py (메뉴 존재 확인, 합계 계산)
 → repositories/order_repo.py (INSERT INTO orders)
 → db.py (cafe.db)
 → 응답 JSON → 화면에 "주문 완료"
```

### 2교시 — Claude Code × VS Code 핵심 정리

VS Code에 Claude Code 확장 설치 및 사용법, 그리고 반복 작업을 프롬프트 파일로 저장해 부르는 **스킬(Skill)** 기능에 대해 학습했습니다.

| 핵심 기능 | 설명 |
|----------|------|
| **권한 모드** | Manual (매번 확인), Plan (계획만 수립) |
| **컨텍스트** | Claude는 "보여 준 코드"만 압니다 (@파일 지정 중요) |
| **계획 → 변경 확인** | `/plan`으로 계획 받기 → diff 확인 → 수락/거절 |
| **Rewind** | 잘못 고쳤으면 이전 상태로 되돌리기 |
| **CLAUDE.md** | 대화마다 항상 읽는 프로젝트 규칙 파일 |
| **스킬(Skill)** | 자주 쓰는 프롬프트를 `.claude/skills/이름/SKILL.md`에 저장 후 `/이름`으로 호출 |

상세 내용: [`20261128/README.md`](./20261128/README.md)

---

## 🗄️ 2026-11-29: SQLite3 데이터베이스

**폴더:** [`20261129/`](./20261129)

오늘은 **SQLite3**로 데이터베이스 언어를 배웠습니다. SQL의 CRUD(생성·조회·수정·삭제)와 테이블 설계(PK, FK, NOT NULL, UNIQUE, CHECK, DEFAULT)를 실습했습니다.

### 실습 파일

| 파일 | 설명 |
|------|------|
| [`db_sample.py`](./20261129/db_sample.py) | Python + sqlite3로 DB 연결, 테이블 생성, INSERT/SELECT/UPDATE/DELETE 실습 |
| [`DB_Test/cafe_sample.sql`](./20261129/DB_Test/cafe_sample.sql) | 카페 DB 샘플 스키마 (5개 테이블 + 예시 데이터) |

### `db_sample.py` 주요 내용

```python
import sqlite3

conn = sqlite3.connect("test.db")        # DB 연결

# C: 테이블 생성
conn.execute("""CREATE TABLE menus (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL, price INTEGER NOT NULL)""")
conn.commit()

# C: 데이터 삽입
conn.execute("INSERT INTO menus (name, price) VALUES (?, ?)", ("아메리카노", 4000))
conn.commit()

# R: 전체 조회
rows = conn.execute("SELECT * from menus").fetchall()

# U: 수정
conn.execute("UPDATE menus SET price = ? WHERE name = ?", (3000, "아메리카노"))
conn.commit()

# D: 삭제
conn.execute("DELETE FROM menus WHERE id = ?", (1,))
conn.commit()

conn.close()
```

### `cafe_sample.sql` — 5개 테이블 구조

| 테이블 | 설명 | 주요 제약조건 |
|--------|------|--------------|
| `categories` | 분류 (커피, 차, 에이드, 디저트) | PRIMARY KEY, UNIQUE, NOT NULL |
| `menus` | 메뉴 (이름, 가격, 칼로리 등) | INTEGER, REAL, TEXT, BLOB, DEFAULT, CHECK, FK |
| `customers` | 손님 (이름, 이메일, 전화번호, 포인트) | UNIQUE, NULL 허용, TEXT로 날짜 저장 |
| `orders` | 주문 (손님 1명 → 주문 여러 건, 1:N) | FK, CHECK (상태 값 제한) |
| `order_items` | 주문 상세 (주문 × 메뉴, 복합 PK) | FK 2개, 복합 PRIMARY KEY, CHECK (수량 1~20) |

상세 내용: 파일을 직접 열어 확인하세요.

---

## 🗂 전체 구조

```
git-test/
├── README.md                      # 이 파일 (일별 학습 내용 모음)
├── 20261126/                      # 11월 26일: 파이썬 기초 & OOP
│   ├── README.md
│   └── dungeon_escape/            # 던전 탈출 게임
├── 20261127/                      # 11월 27일: 웹 서버 & 네트워크
│   ├── README.md
│   ├── diagram.py                 # Mermaid 아키텍처 다이어그램
│   └── practice.py                # 실습 코드
├── 20261128/                      # 11월 28일: 풀스택 서버 구조 & Claude Code
│   └── README.md                  # 1교시 풀스택 데모, 2교시 Claude Code 스킬
└── 20261129/                      # 11월 29일: SQLite3 데이터베이스
    ├── db_sample.py               # SQLite3 CRUD 실습 (Python)
    └── DB_Test/
        └── cafe_sample.sql        # 카페 DB 스키마 (5개 테이블)
```

---

> 💡 각 날짜 폴더의 상세 내용은 해당 폴더 안의 `README.md` 파일을 참고하세요.


---#   A X - f u l l s t a c k  
 