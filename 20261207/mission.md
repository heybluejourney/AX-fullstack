
나는 FastAPI + SQLAlchemy + PostgreSQL(RDS) 서비스를 운영 중이다.
아래는 지난 1시간 성능 지표와 느린 쿼리 3개다.

```
[CPU 85%, DatabaseConnections 180/200, ReadIOPS 높음, WriteIOPS 낮음]

-- Q1. 주문 내역 조회 / 호출 12,000회, 평균 850ms
SELECT * FROM orders WHERE user_id = $1 ORDER BY created_at DESC LIMIT 20;
-- EXPLAIN: Seq Scan on orders (rows=5,000,000)

-- Q2. 상품 상세의 리뷰 조회 / 호출 48,000회, 평균 15ms
SELECT * FROM reviews WHERE product_id = $1;
-- 상품 목록 API 1번 호출 시 20번씩 반복 실행됨

-- Q3. 대시보드 카테고리별 매출 / 호출 3,600회, 평균 2,400ms
SELECT category, SUM(amount) FROM orders
WHERE created_at >= now() - interval '7 days'
GROUP BY category;
-- 결과는 1분 동안 거의 바뀌지 않음
```

---

# 풀이

## 0. 전체 진단

### 지표 해석

| 지표 | 해석 |
|---|---|
| CPU 85% | DB가 계산하느라 바쁘다 |
| DatabaseConnections 180/200 | 느린 쿼리가 연결을 오래 붙잡아서 연결이 거의 꽉 찼다 |
| ReadIOPS 높음, WriteIOPS 낮음 | **읽기가 병목**이다. 쓰기는 문제가 아니다 |

> 지표 확인 위치: RDS 콘솔 → 데이터베이스 → 인스턴스 → **모니터링** 탭 (또는 CloudWatch).
> 어떤 쿼리가 원인인지는 Performance Insights나 `pg_stat_statements`로 찾는다.

### 쿼리별 1시간 DB 사용 시간 (호출 수 × 평균 시간)

| 쿼리 | 계산 | 총 소요 시간 | 우선순위 |
|---|---|---|---|
| Q1 | 12,000회 × 0.85초 | 약 10,200초 | 1 |
| Q3 | 3,600회 × 2.4초 | 약 8,640초 | 2 |
| Q2 | 48,000회 × 0.015초 | 약 720초 | 3 (대신 호출 수와 연결 점유가 문제) |

---

## Q1. 주문 내역 조회 → 인덱싱

### 원인
- `EXPLAIN` 결과가 `Seq Scan on orders (rows=5,000,000)`이다. 20건을 찾으려고 500만 건을 처음부터 끝까지 읽는다.
- `WHERE user_id = $1`에 쓰인 `user_id`에 **인덱스가 없다**.
- "요청이 많아서"가 아니라 "쿼리 하나가 비효율적이어서" 생긴 문제다. 그래서 복제본을 늘려도 각 복제본이 똑같이 풀 스캔을 하므로 소용없다.

### 해결

```sql
CREATE INDEX CONCURRENTLY idx_orders_user_created
ON orders (user_id, created_at DESC);
```

- **복합 인덱스**: `user_id`로 찾고, `created_at` 순으로 이미 정렬되어 있어서 정렬 작업 없이 앞에서 20건만 읽고 끝난다.
- **컬럼 순서**: `=` 비교 컬럼(`user_id`)을 앞에, 정렬 컬럼(`created_at`)을 뒤에 둔다.
- **`CONCURRENTLY`**: 운영 중인 서비스이므로 인덱스를 만드는 동안 테이블 쓰기가 막히지 않게 한다.
- `SELECT *` 대신 화면에 필요한 컬럼만 가져온다.

### 확인
- `EXPLAIN ANALYZE`를 다시 실행해서 `Index Scan using idx_orders_user_created`로 바뀌었는지 확인한다.

---

## Q2. 리뷰 조회 → N+1 문제 해결

### 원인
- 상품 목록 API 1번 호출에 리뷰 쿼리가 **상품 수만큼(20번)** 반복 실행된다. 전형적인 **N+1 문제**다.
  - 상품 목록 1번("1") + 상품마다 리뷰 조회 20번("N")
- SQLAlchemy의 기본 **지연 로딩(lazy loading)** 때문이다. 반복문 안에서 `p.reviews`에 처음 접근할 때마다 쿼리가 나간다.

```python
products = db.query(Product).limit(20).all()   # 1번
for p in products:
    p.reviews                                   # 매번 쿼리 → 20번
```

- 쿼리 하나는 15ms로 빠르지만 **횟수**가 문제다.
  - 48,000회 ÷ 20 = 실제 API 호출은 2,400번이다. 2,400번이면 될 일을 48,000번 한다.
  - 쿼리마다 DB 왕복과 연결 점유가 생겨서 연결 수(180/200)를 늘린다.
  - API 응답 1번에 최소 15ms × 20 = 300ms가 쌓인다.

### 해결 1: SQL에서는 `IN`으로 20번을 1번으로 합친다

```sql
-- 고치기 전 (20번)
SELECT * FROM reviews WHERE product_id = 101;
SELECT * FROM reviews WHERE product_id = 102;
-- ...

-- 고친 후 (1번)
SELECT * FROM reviews WHERE product_id IN (101, 102, ..., 120);
```

- `=`는 값 하나와 같은 것을, `IN (...)`은 괄호 안 여러 값 중 하나라도 같은 것을 찾는다.

### 해결 2: SQLAlchemy에서는 `selectinload`를 쓴다

```python
from sqlalchemy.orm import selectinload

products = (
    db.query(Product)
    .options(selectinload(Product.reviews))   # 리뷰를 IN으로 한 번에 미리 가져온다
    .limit(20)
    .all()
)
for p in products:
    p.reviews          # 이미 불러와 둬서 추가 쿼리 없음
```

- 쿼리가 **상품 1번 + 리뷰 1번 = 총 2번**으로 줄어든다.

### 보조: `product_id` 인덱스

```sql
CREATE INDEX CONCURRENTLY idx_reviews_product_id
ON reviews (product_id);
```

- `WHERE product_id IN (...)`으로 찾으므로 인덱스가 있어야 풀 스캔을 하지 않는다. 이미 있다면 생략한다(`EXPLAIN`으로 확인).

### 효과

| | 고치기 전 | 고친 후 |
|---|---|---|
| API 1번당 리뷰 쿼리 | 20번 | 1번 |
| 1시간 리뷰 쿼리 수 | 48,000번 | 2,400번 |

---

## Q3. 대시보드 카테고리별 매출 → 캐싱

### 원인
- 한 번에 2.4초 걸리는 무거운 집계를 **1초에 1번꼴(1시간 3,600회)** 반복한다.
- 그런데 **결과는 1분 동안 거의 바뀌지 않는다**. 같은 답을 매번 새로 계산하고 있다.
- "자주 읽히지만 잘 바뀌지 않는 데이터"이므로 캐싱이 가장 효과적이다.

### 해결: Redis 캐시 어사이드 + TTL 60초

```
요청 → Redis에 결과 있음? ─ 있음 → 바로 반환 (수 ms)
                         └ 없음 → DB에서 계산 (2.4초) → Redis에 60초 저장 → 반환
```

```python
import json
import redis
from sqlalchemy import text

r = redis.Redis(host="localhost", port=6379)

@app.get("/dashboard/category-sales")
def category_sales(db: Session = Depends(get_db)):
    cached = r.get("dashboard:category_sales")       # 1. 캐시 먼저 확인
    if cached:
        return json.loads(cached)                     # 2. 히트 → 바로 반환

    rows = db.execute(text("""
        SELECT category, SUM(amount) AS total FROM orders
        WHERE created_at >= now() - interval '7 days'
        GROUP BY category
    """)).mappings().all()                            # 3. 미스 → DB에서 계산
    result = [dict(row) for row in rows]

    r.setex("dashboard:category_sales", 60, json.dumps(result, default=str))  # 4. 60초 저장
    return result
```

- `setex(키, 60, 값)`: 60초 뒤 자동으로 사라지게 저장한다(**TTL**).
- TTL을 60초로 잡은 이유: 문제에서 "1분 동안 거의 안 바뀐다"고 했고, 대시보드는 최대 1분 전 숫자가 보여도 괜찮다.

### 효과

| | 고치기 전 | 고친 후 |
|---|---|---|
| 1시간 DB 계산 횟수 | 3,600번 | 약 60번 |
| DB 사용 시간 | 약 8,640초 | 약 144초 |
| 대부분의 응답 속도 | 2.4초 | 수 ms |

### 보조
- **`created_at` 인덱스**: 캐시가 빌 때(1분에 1번) 하는 계산도 빠르게 하려면 `created_at`에 인덱스가 있으면 좋다. Q1의 `(user_id, created_at)` 인덱스는 앞 컬럼(`user_id`) 조건이 없어서 여기서는 쓰이지 않는다.
- **다른 방법**: PostgreSQL의 **머티리얼라이즈드 뷰**로 결과를 저장해 두고 1분마다 새로 고칠 수도 있다. Redis를 따로 운영하지 않아도 된다.

---

## 최종 정리

| 문제 | 원인 | 해결 | 수업 개념 |
|---|---|---|---|
| Q1 | 인덱스가 없어서 풀 스캔 | `(user_id, created_at DESC)` 복합 인덱스 | 인덱싱 |
| Q2 | 반복문 안에서 20번 쿼리 (N+1) | `IN` / `selectinload` + `product_id` 인덱스 | 쿼리 튜닝 |
| Q3 | 안 바뀌는 무거운 집계를 매번 반복 | Redis 캐시 + TTL 60초 | 캐싱 |

- 세 문제 모두 **서버를 늘리지 않고** 해결했다. "가장 싸고 쉬운 방법부터"라는 최적화 순서를 그대로 따른 것이다.
- 수직 확장(서버 사양 올리기)이나 읽기/쓰기 분리(복제본 추가)는 이렇게 고친 뒤에도 느릴 때 고민한다.
- 고친 뒤에는 CPU, 연결 수, ReadIOPS 지표와 `EXPLAIN ANALYZE`를 다시 확인해서 실제로 좋아졌는지 검증한다.