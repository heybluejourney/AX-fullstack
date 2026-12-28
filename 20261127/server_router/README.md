# 단어장 API (FastAPI + 라우터 분리)

오늘 강사님께 배운 **웹서버 / WAS / DB 네트워크 구조**를 바탕으로 만든 단어장 API입니다.

FastAPI의 `APIRouter`를 사용해서 역할을 분리한 구조입니다.

---

## 📁 폴더 구조

```
server_router/
├── __init__.py      # 패키지 마커 (빈 파일)
├── schemas.py       # Pydantic 데이터 모델 (요청/응답 모양 정의)
├── database.py      # 인메모리 DB (단어 CRUD 처리)
├── words_router.py  # APIRouter (/words 엔드포인트 모음)
├── main.py          # FastAPI 앱 진입점 (라우터 포함)
└── README.md        # 이 파일
```

---

## 🔗 수업 내용과 연결

강사님 수업 다이어그램(`diagram.py`)에서 WAS 안쪽 구조는 이렇습니다.

| 수업 다이어그램 | 이 프로젝트의 파일 | 역할 |
|----------------|-------------------|------|
| `main.py` | `main.py` | FastAPI 앱 시작점 (주방 문 열기) |
| `routers/orders.py` | `words_router.py` | `/words` 경로 요청을 담당하는 라우터 |
| `services.py` | `database.py` | 실제 비즈니스 로직 (단어 저장/조회/삭제) |
| `models.py` | `schemas.py` | 데이터 모양 정의 (Pydantic 모델) |

> 실제 서비스에서는 `database.py`가 SQLAlchemy 등을 써서 **PostgreSQL/MySQL DB**와 연결되지만,  
> 이 예제에서는 이해를 돕기 위해 파이썬 딕셔너리(`dict`)를 인메모리 DB로 사용했습니다.

---

## 🚀 실행 방법

### 1. 패키지 설치
```powershell
pip install fastapi uvicorn[standard]
```

### 2. 서버 실행
```powershell
cd C:\Users\ICT01\Documents\test\git-test\20261127\server_router
python -m uvicorn main:app --reload --port 8000
```

### 3. API 문서 접속 (Swagger UI)
브라우저에서 열기:
```
http://127.0.0.1:8000/docs
```

"Try it out" 버튼을 눌러 각 API를 직접 테스트할 수 있습니다.

---

## 📡 API 엔드포인트

모든 경로 접두사는 `/words`입니다.

| 메서드 | 경로 | 기능 | 상태 코드 |
|--------|------|------|----------|
| `POST` | `/words/` | 단어와 뜻 저장 | `201 Created` |
| `GET` | `/words/` | 단어 전체 목록 조회 | `200 OK` |
| `DELETE` | `/words/{word_id}` | ID로 특정 단어 삭제 | `204 No Content` |

### 요청/응답 예시

**단어 저장** (`POST /words/`)
```json
요청:  {"word": "apple", "meaning": "사과"}
응답:  {"id": "550e8400-e29b-41d4-a716-446655440000", "word": "apple", "meaning": "사과"}
```

**목록 조회** (`GET /words/`)
```json
응답:  {"words": [...], "count": 3}
```

**단어 삭제** (`DELETE /words/{word_id}`)
```json
응답:  (본문 없음, 204 No Content)
```

---

## 📝 파일별 상세 설명

### `schemas.py`
Pydantic을 사용해서 "데이터가 어떤 모양인지"를 정의합니다.
- `WordBase`: 단어와 뜻 필드
- `WordCreate`: 클라이언트가 보낼 데이터 (id 없음)
- `Word`: 서버가 반환할 데이터 (서버 생성 id 포함)
- `WordList`: 목록 조회 응답 (단어 리스트 + 개수)

FastAPI가 이 스키마를 보고 자동으로:
1. 요청 데이터 검증 (잘못된 형식이면 422 에러)
2. `/docs` 페이지 자동 생성

### `database.py`
인메모리 데이터베이스 클래스(`WordDatabase`)입니다.
- `create()`: 새 단어 생성 + 저장
- `list_all()`: 전체 단어 조회
- `get()`: ID로 특정 단어 조회
- `delete()`: ID로 단어 삭제
- `count()`: 단어 개수

앱 전체에서 한 번만 생성되는 **싱글톤 인스턴스**(`word_db`)를 사용합니다.

### `words_router.py`
`APIRouter`로 `/words` 경로에 대한 엔드포인트 3개를 정의합니다.
- `POST /words/`: 단어 저장
- `GET /words/`: 단어 목록 조회
- `DELETE /words/{word_id}`: 단어 삭제

### `main.py`
FastAPI 애플리케이션의 진입점입니다.
- `app = FastAPI()`로 앱 객체 생성
- `app.include_router(router)`로 `words_router`에 정의된 경로들을 등록

---

## 💡 다음 단계 아이디어

- [ ] SQLite나 PostgreSQL과 실제 DB 연결 (`database.py` 수정)
- [ ] 단어 수정 기능 (`PUT /words/{word_id}`) 추가
- [ ] 단어 검색 기능 (`GET /words/search?word=apple`) 추가
- [ ] 인증 기능 추가 (로그인한 사용자만 단어 저장 가능)