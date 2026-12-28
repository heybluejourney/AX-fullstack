# CLAUDE.md

이 저장소는 날짜별 폴더(예: `20261203/`)로 구성된 학습용 실습 저장소입니다.

## 코드 작성 규칙

- **학습자가 코드를 이해할 수 있도록 주석을 충분히 작성한다.**
  - 주석은 한국어로 작성한다.
  - 각 함수/주요 블록이 "무엇을, 왜" 하는지 설명한다.
  - 처음 등장하는 문법, 라이브러리 함수, 옵션(예: `timeout`, `encoding="utf-8-sig"`)은 의미를 짧게 풀어 쓴다.
- **외부 라이브러리를 사용하면 파일 상단 주석에 정리한다.**
  - 설치 명령어 (`pip install ...`)
  - 각 라이브러리 이름, 설치된 버전, 무슨 역할을 하는지
  - 기본 내장 모듈과 외부 라이브러리를 구분해서 import 한다.

## 스킬

### `/data-load`: 공공데이터 API → PostgreSQL 적재

- **위치**: `~/.claude/skills/data-load/SKILL.md` (사용자 전역 스킬, 이 저장소에는 파일이 없음)
- **언제 쓰나**: 공공데이터 API를 받아 DB에 넣는 작업. "API 받아서 DB에 넣어줘" 같은 요청이면 이 스킬을 따른다.
- **사용법**: `/data-load <API 서비스 이름> [작업 폴더] [DB 이름]`
  - 예: `/data-load 한국부동산원_청약홈 분양정보 조회 서비스 20261210/data_pipeline budongsan`
  - 작업 폴더를 빼면 오늘 날짜 폴더(`YYYYMMDD/data_pipeline`)를 쓴다.
- **순서**: ① 수집 → ② 정제 → ③ 원본 적재(public, API 1개 = 테이블 1개) → ④ 정규화(core, ERD 검토 후) → ⑤ 무결성 테스트(pytest) → README 정리
- **범위 밖**: 분석·시각화·아티팩트는 요청이 있을 때만 한다.
- **참고 예시**: [20261203/data_pipeline/](20261203/data_pipeline/) (청약홈 API 10개 → 원본 10 + core 13, 테스트 200개)
- `.env`의 DB 비밀번호와 API 키 값은 출력하지 않는다.

### `/db-refine`: 이미 만들어진 DB → 정제 · 정규화 · 무결성 테스트

- **위치**: `~/.claude/skills/db-refine/SKILL.md` (사용자 전역 스킬)
- **언제 쓰나**: SQL로 이미 만들어져 데이터가 들어 있는 DB를 정리하는 작업. API 수집은 하지 않는다. (새로 수집하려면 `/data-load`)
- **사용법**: `/db-refine <DB 이름> [원본 스키마(기본 public)] [작업 폴더]`
  - 예: `/db-refine budongsan public 20261210/db_refine`
  - 작업 폴더를 빼면 오늘 날짜 폴더(`YYYYMMDD/db_refine`)를 쓴다.
- **순서**: DB 조사(읽기 전용) → ② 정제(SQL 함수) → ③ 정제 계층 적재(`clean` 스키마) → ④ 정규화(`core`, ERD 검토 후) → ⑤ 무결성 테스트 → README 정리
- **원칙**: 원본 스키마는 읽기만 한다(UPDATE·DELETE·ALTER·DROP 금지). 원본이 그대로인지도 테스트(`test_source_untouched.py`)로 확인한다.
- **범위 밖**: 분석·시각화·아티팩트는 요청이 있을 때만 한다.

| 비교 | `/data-load` | `/db-refine` |
|---|---|---|
| 시작점 | 공공데이터 API | 이미 데이터가 있는 DB |
| ① 수집 | 함 | 안 함 (대신 DB 조사) |
| 정제 위치 | 파이썬 (적재 전) | SQL 함수 (DB 안) |
| 계층 | public(원본) → core | 원본(읽기 전용) → clean → core |
