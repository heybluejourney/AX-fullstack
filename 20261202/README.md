# 1교시 - Postgre DB library

`psycopg`는 **Python용 PostgreSQL 데이터베이스 어댑터(드라이버)**입니다. 
Python 코드에서 PostgreSQL 데이터베이스에 연결하고 SQL을 실행할 수 있게 해주는 라이브러리입니다.

---

### 1. 주요 버전

| 버전 | 설명 |
|------|------|
| **psycopg1** | 구버전, 현재는 거의 사용되지 않음 |
| **psycopg2** | 가장 널리 사용되는 버전. DB API 2.0 스펙 준수 |
| **psycopg3 (psycopg v3)** | 최신 버전. 비동기(asyncio) 지원 강화, 타입 힌트 개선, 성능 향상 |

보통 "psycopg"라고 하면 현재는 **psycopg2** 또는 **psycopg3**를 의미합니다.

---

### 2. 주요 특징

- **DB API 2.0 준수**: Python 표준 데이터베이스 인터페이스 스펙을 따릅니다.
- **자동 커밋/롤백**: 트랜잭션 관리가 편리합니다.
- **서버사이드 커서**: 대량의 데이터를 효율적으로 처리할 수 있습니다.
- **COPY 명령어 지원**: 대량 데이터 가져오기/내보내기에 유용합니다.
- **파라미터 바인딩**: SQL 인젝션 공격을 방지하는 안전한 쿼리 실행을 지원합니다.
- **비동기 지원**: psycopg3에서 `asyncio` 기반 비동기 연결을 공식 지원합니다.

---

### 3. 설치 방법

```bash
# psycopg2 설치 (가장 일반적)
pip install psycopg2-binary

# psycopg3 설치 (최신 버전)
pip install psycopg[binary,pool]
```

> `-binary` 패키지는 libpq(PostgreSQL 클라이언트 라이브러리)를 별도로 설치하지 않아도 사용 가능하도록 바이너리를 포함하고 있어 편리합니다.

---

### 4. 기본 사용 예시 (psycopg2)

```python
import psycopg2

# 1. 연결 생성
conn = psycopg2.connect(
    host="localhost",
    database="mydb",
    user="myuser",
    password="mypassword",
    port="5432"
)

# 2. 커서 생성
cur = conn.cursor()

# 3. SQL 실행 (파라미터 바인딩으로 SQL 인젝션 방지)
cur.execute("SELECT id, name FROM users WHERE age > %s", (25,))

# 4. 결과 가져오기
rows = cur.fetchall()
for row in rows:
    print(row)

# 5. 자원 해제
cur.close()
conn.close()
```

---

### 5. 요약

`psycopg`는 **Python에서 PostgreSQL을 다루기 위한 사실상 표준 라이브러리**입니다. 웹 애플리케이션( Django, Flask 등 )이나 데이터 분석 스크립트에서 PostgreSQL과 연동할 때 가장 많이 사용됩니다.



---
# 2교시
---

### 1. 명령어 분해

```sql
SELECT table_name FROM information_schema.tables
```

이 명령어는 **데이터베이스에 있는 테이블 이름 목록을 조회하는 표준 SQL 쿼리**입니다. PostgreSQL뿐만 아니라 MySQL, SQL Server 등 대부분 관계형 데이터베이스에서 동작합니다(ANSI SQL 표준).

---



| 부분 | 의미 |
|------|------|
| `SELECT table_name` | 테이블 이름 컬럼만 선택해서 보여줌 |
| `FROM information_schema.tables` | 데이터베이스의 메타정보(정보 스키마) 중 `tables` 뷰에서 조회 |

---

### 2. `information_schema`란?

`information_schema`는 **데이터베이스 자체에 대한 메타정보(데이터 사전)**를 담고 있는 스키마입니다.  
예: 테이블 목록, 컬럼 정보, 제약 조건, 뷰 정의 등 데이터베이스 구조 자체를 설명하는 정보들이 저장되어 있습니다.

`tables` 뷰에는 현재 데이터베이스에 존재하는 **모든 테이블과 뷰**에 대한 정보가 한 행씩 들어 있습니다.

---

### 3. 주요 컬럼 (예시)

`information_schema.tables`에는 다음과 같은 유용한 컬럼들이 있습니다:

| 컬럼 | 설명 |
|------|------|
| `table_catalog` | 데이터베이스 이름 |
| `table_schema` | 스키마 이름 (예: `public`, `information_schema`) |
| `table_name` | 테이블 이름 |
| `table_type` | 객체 유형 (`BASE TABLE`: 일반 테이블, `VIEW`: 뷰 등) |

---

### 4. 실용적인 예시

#### ① 모든 테이블 조회 (기본)
```sql
SELECT table_name FROM information_schema.tables;
```

#### ② 특정 스키마만 조회 (예: `public` 스키마)
시스템 테이블이나 다른 스키마 테이블을 제외하고, 애플리케이션 테이블만 보고 싶을 때:
```sql
SELECT table_name 
FROM information_schema.tables 
WHERE table_schema = 'public';
```

#### ③ 뷰 제외하고 실제 테이블만 조회
```sql
SELECT table_name 
FROM information_schema.tables 
WHERE table_schema = 'public' 
  AND table_type = 'BASE TABLE';
```

#### ④ 테이블 이름 오름차순 정렬
```sql
SELECT table_name 
FROM information_schema.tables 
WHERE table_schema = 'public'
ORDER BY table_name;
```

---

### 5. PostgreSQL 전용 대안

PostgreSQL을 사용 중이라면, PostgreSQL 자체 카탈로그를 이용하는 방법도 있습니다:

```sql
SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname = 'public';
```

- `information_schema.tables`: 표준 SQL이라 이식성이 좋음 (다른 DB에서도 유사하게 사용 가능)
- `pg_catalog.pg_tables`: PostgreSQL 전용, 더 자세한 정보 제공 가능

---

### 6. Python(psycopg) 연동 예시

이전에 질문하신 `psycopg`와 함께 사용하면 다음과 같습니다:

```python
import psycopg2

conn = psycopg2.connect(
    host="localhost",
    database="mydb",
    user="myuser",
    password="mypassword"
)

cur = conn.cursor()
cur.execute("""
    SELECT table_name 
    FROM information_schema.tables 
    WHERE table_schema = 'public'
      AND table_type = 'BASE TABLE'
""")

tables = cur.fetchall()
for table in tables:
    print(table[0])

cur.close()
conn.close()
```

---

### 7. 주의사항

- **권한**: 현재 연결된 사용자가 접근 권한을 가진 테이블만 보입니다. 모든 테이블을 보려면 충분한 권한(예: 슈퍼유저 또는 해당 스키마 사용 권한)이 필요합니다.
- **대소문자**: PostgreSQL에서 테이블 이름을 생성할 때 따옴표(`"`)로 대소문자를 구분했다면, 조회 시에도 정확한 대소문자를 맞춰야 할 수 있습니다.

요약하자면, 이 쿼리는 **"지금 접속한 데이터베이스에 어떤 테이블이 있는지 목록을 알아내는 명령어"**입니다. 특정 스키마나 테이블 유형으로 필터링해서 사용하면 더 유용합니다.


**INNER JOIN**은 두 테이블을 지정한 조건(조인 조건)에 맞춰 **둘 다 존재하는 데이터만** 합쳐서 보여주는 SQL 조인 방식입니다. 한쪽 테이블에만 있고 다른 쪽에는 일치하는 데이터가 없는 행은 **결과에서 제외**됩니다.

---

### 1. 기본 개념

INNER JOIN은 다음과 같은 원리로 작동합니다.

| 테이블 A | 테이블 B | 조인 결과 |
|----------|----------|-----------|
| 데이터 O | 데이터 O | ✅ 포함 |
| 데이터 O | 데이터 X | ❌ 제외 |
| 데이터 X | 데이터 O | ❌ 제외 |
| 데이터 X | 데이터 X | ❌ 제외 |

즉, **교집합(Intersection)**만 가져오는 셈입니다. 벤 다이어그램으로 보면 두 원이 겹치는 부분만 선택합니다.

---

### 2. 기본 문법

```sql
SELECT 열 목록
FROM 테이블1
INNER JOIN 테이블2
  ON 테이블1.공통열 = 테이블2.공통열;
```

`INNER` 키워드는 생략 가능합니다. `JOIN`만 써도 기본적으로 INNER JOIN이 됩니다.

```sql
-- 이 두 문장은 동일합니다.
SELECT * FROM A INNER JOIN B ON A.id = B.id;
SELECT * FROM A JOIN B ON A.id = B.id;
```

---

### 3. 구체적 예시 (이전 질문 테이블 활용)

이전 질문에서 사용했던 테이블로 설명해보겠습니다.

**테이블: enrollment (수강 내역)**
| enrollment_id | student_id | course_id |
|---------------|------------|-----------|
| 1 | 101 | 201 |
| 2 | 102 | 201 |
| 3 | 103 | 202 |

**테이블: student (학생)**
| student_id | name | dept_id |
|------------|------|---------|
| 101 | 김철수 | 1 |
| 102 | 이영희 | 2 |
| 104 | 박민수 | NULL | ← enrollment에 없는 학생

**INNER JOIN 쿼리**

```sql
SELECT s.name AS 학생, e.course_id AS 강의번호
FROM enrollment e
INNER JOIN student s ON s.student_id = e.student_id;
```

**결과**
| 학생 | 강의번호 |
|------|----------|
| 김철수 | 201 |
| 이영희 | 201 |

**박민수(student_id=104)**는 `enrollment` 테이블에 기록이 없어서 결과에서 **제외**되었습니다.  
반대로 `enrollment`에만 있고 `student`에 없는 학생이 있다면 그 행 역시 제외됩니다.

---

### 4. LEFT JOIN과 비교

이전 질문에서 학생 학과를 가져올 때 `LEFT JOIN`을 쓴 이유와 대조하면 이해하기 쉽습니다.

```sql
-- INNER JOIN: 학생이 없으면 수강 기록 자체도 버림
FROM enrollment e
INNER JOIN student s ON s.student_id = e.student_id

-- LEFT JOIN: 수강 기록은 유지하되, 학생 정보가 없으면 NULL로 채움
FROM enrollment e
LEFT JOIN student s ON s.student_id = e.student_id
```

| 비교 항목 | INNER JOIN | LEFT JOIN |
|-----------|-----------|-----------|
| 왼쪽 테이블 행 보존 | ❌ 조건 안 맞으면 제외 | ✅ 모두 유지 |
| 오른쪽 테이블 행 보존 | ❌ 조건 안 맞으면 제외 | ❌ 조건 안 맞으면 제외 |
| 일치하지 않는 데이터 | 결과에 없음 | 오른쪽 열은 NULL |

---

### 5. 특징 및 주의사항

1. **NULL 값은 조인되지 않습니다**  
   `ON` 조건에서 `NULL = NULL`은 참이 되지 않으므로, NULL이 포함된 행은 INNER JOIN 결과에서 사라집니다. (특정 DB에서 `IS NULL`로 명시하지 않는 한)

2. **중복 행이 나올 수 있습니다**  
   조인 조건에 해당하는 행이 여러 개인 경우 카테시안 곱처럼 중복 행이 생성될 수 있습니다.

3. **성능**  
   인덱스가 걸려 있지 않은 대용량 테이블 간 INNER JOIN은 느릴 수 있습니다. 조인 컬럼에 인덱스를 걸면 속도가 크게 개선됩니다.

4. **3개 이상 테이블 조인 가능**  
   이전 질문처럼 여러 테이블을 연쇄적으로 INNER JOIN할 수 있습니다.

---

### 6. 요약

> **INNER JOIN = 두 테이블의 공통 조건을 만족하는 행만 추출**  
> 한쪽이라도 일치하는 데이터가 없으면 그 행은 결과에 나타나지 않습니다.

수강 기록이 있는 학생만 보고 싶을 때, 주문이 있는 고객만 집계할 때 등 **"둘 다 있어야 의미 있는 데이터"**를 조회할 때 가장 많이 사용됩니다.