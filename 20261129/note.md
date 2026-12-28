# DBMS 종류

DBMS(Database Management System)는 데이터 모델과 저장 방식에 따라 크게 RDBMS, NoSQL, 기타 유형으로 분류된다.

## 1. 대표적인 DBMS

### 1-1. 관계형 DBMS (RDBMS)
테이블(행/열)과 SQL을 사용하며, ACID 트랜잭션을 지원한다.

| 제품 | 특징 |
|---|---|
| Oracle Database | 상용, 대규모 엔터프라이즈 시장 점유율 높음 |
| MySQL | 오픈소스, 웹 서비스에서 널리 사용 (Oracle 소유) |
| MariaDB | MySQL 포크, 오픈소스 |
| PostgreSQL | 오픈소스, 확장성·표준 준수 우수 |
| Microsoft SQL Server | 상용, Windows/.NET 환경에 강점 |
| IBM Db2 | 상용, 메인프레임·금융권 |
| SQLite | 서버 없는 임베디드 DB, 모바일/로컬 앱 |
| Tibero | 국산 상용 (TmaxSoft), Oracle 호환 |

**RDBMS란?**
데이터를 **표(테이블)** 형태로 저장하고, 표와 표를 **관계(키)**로 연결해서 쓰는 DB이다. 엑셀 시트 여러 장을 서로 연결해 놓은 것과 비슷하다. 조회·수정은 **SQL**이라는 표준 언어로 하기 때문에, 제품이 달라도 기본 문법은 거의 같다.

**핵심 개념**

| 개념 | 설명 | 예시 |
|---|---|---|
| 테이블 | 같은 종류의 데이터를 모아 둔 표 | `고객`, `주문` |
| 행(Row) / 열(Column) | 행은 데이터 한 건, 열은 항목(속성) | 고객 1명 = 행 1개, 이름·전화번호 = 열 |
| 스키마 | 테이블의 열 이름과 타입을 미리 정해 둔 설계 | `이름: 문자열, 나이: 정수` |
| 기본키 (PK) | 각 행을 구분하는 고유 값 | 고객ID |
| 외래키 (FK) | 다른 테이블의 PK를 참조해 테이블을 연결 | 주문 테이블의 고객ID |
| JOIN | 연결된 테이블을 합쳐서 조회 | 주문 + 고객 이름 같이 보기 |
| 트랜잭션 (ACID) | 여러 작업을 "전부 성공 아니면 전부 취소"로 묶는 것 | 계좌이체: 출금과 입금이 함께 성공해야 함 |

**왜 테이블을 나누어 저장하나? (정규화)**
고객 정보를 주문마다 반복해서 적으면 전화번호가 바뀔 때 모든 주문을 고쳐야 한다. 그래서 `고객` 테이블에 한 번만 저장하고, `주문`에서는 고객ID만 가리키게 한다. 데이터 **중복과 불일치를 막는 것**이 RDBMS의 장점이다. 대신 조회할 때 JOIN이 필요하다.

**제품별 차이 (처음 고른다면)**

| 제품 | 한 줄 정리 | 이럴 때 |
|---|---|---|
| Oracle | 기능이 가장 많고 비싼 상용 | 대기업·금융권 등 기존 시스템이 Oracle인 경우 |
| MySQL / MariaDB | 가볍고 설치·사용이 쉬운 오픈소스 | 일반 웹 서비스, 입문용 |
| PostgreSQL | 오픈소스이면서 기능이 풍부하고 표준에 충실 | 복잡한 쿼리, 데이터 타입(JSON 등)이 필요한 서비스 |
| SQL Server | Microsoft 제품, Windows/.NET과 궁합이 좋음 | C#/.NET 기반 기업 시스템 |
| Db2 | IBM 제품, 메인프레임 | 대형 금융·공공 시스템 |
| SQLite | 서버 없이 파일 하나로 동작 | 앱 내장, 테스트, 학습 |
| Tibero | 국산이며 Oracle과 문법이 비슷 | Oracle에서 국산으로 전환할 때 |

**한계 (그래서 NoSQL이 나옴)**
- 스키마를 미리 정해야 해서 구조가 자주 바뀌면 불편하다.
- 서버 한 대 성능을 올리는 방식(스케일 업)이 기본이라, 데이터가 매우 커지면 분산이 어렵다.
- 트리·그래프처럼 복잡한 관계는 JOIN이 많아져 느려질 수 있다.

### 1-2. NoSQL DBMS
스키마가 유연하고 수평 확장(분산)에 유리하다.

**NoSQL이란?**
"Not Only SQL"의 약자로, 관계형처럼 "테이블 + 행/열 + JOIN" 구조를 쓰지 않는 DB를 통틀어 부르는 말이다. 특정 제품이 아니라 **여러 종류의 DB를 묶은 이름**이다. 그래서 "NoSQL" 안에도 데이터를 저장하는 방식이 서로 다른 4가지 유형이 있다.

**관계형(RDBMS)을 아는 사람 기준으로 비교하면**

| RDBMS에서 쓰던 개념 | NoSQL에서 대응되는 것 (대략) |
|---|---|
| 테이블 | 컬렉션(Collection) 등 (제품마다 다름) |
| 행(Row) | 문서(Document) 또는 키-값 한 쌍 |
| 열(Column) 정의 (스키마) | 없음. 데이터마다 필드가 달라도 됨 |
| JOIN으로 테이블 연결 | 관련 데이터를 한 문서 안에 같이 넣음 |

**유형별 설명**

| 유형 | 어떻게 저장하나 (비유) | 예시 데이터 | 제품 |
|---|---|---|---|
| Key-Value | 사전처럼 `키 → 값` 한 쌍만 저장. 값의 내용은 DB가 신경 쓰지 않음. 가장 단순하고 빠름 | `user:1001:session → "abc123"` | Redis(인메모리), Amazon DynamoDB, Memcached |
| Document | JSON 같은 문서 하나가 한 건의 데이터. 문서마다 필드가 달라도 됨 | `{"name":"김철수","age":30,"hobby":["독서","등산"]}` | MongoDB(JSON/BSON), CouchDB, Couchbase |
| Column-Family | 테이블처럼 생겼지만 행마다 열이 다를 수 있고, 열 단위로 묶어 저장하며 여러 서버에 나눠 담음. 대량 쓰기에 강함 | 센서 ID별로 시간순 측정값을 계속 쌓기 | Apache Cassandra, HBase, ScyllaDB |
| Graph | 데이터를 점(노드)과 선(관계)으로 저장. "친구의 친구" 같은 관계 탐색이 빠름 | `(김철수) -[친구]-> (이영희)` | Neo4j, Amazon Neptune, ArangoDB(멀티모델) |

**RDBMS와 가장 크게 다른 점: 예시로 보기**

주문 정보를 저장한다고 하면:

- **RDBMS**: `주문` 테이블, `주문상품` 테이블, `고객` 테이블로 나누어 저장하고, 조회할 때 JOIN으로 합친다.
- **Document(MongoDB)**: 주문 하나를 문서 하나로 저장하고, 고객 정보와 상품 목록을 그 안에 같이 넣는다.

```json
{
  "orderId": 1,
  "customer": { "name": "김철수", "phone": "010-1234-5678" },
  "items": [
    { "product": "노트북", "qty": 1 },
    { "product": "마우스", "qty": 2 }
  ]
}
```

- 장점: JOIN 없이 한 번에 읽어서 빠르고, 필드를 추가해도 테이블 구조를 바꿀 필요가 없다.
- 단점: 같은 고객 정보가 여러 문서에 중복 저장될 수 있고, 데이터 무결성(중복·불일치 방지)은 개발자가 직접 신경 써야 한다.

**왜 여러 종류가 있나?**
RDBMS는 "범용 도구"라면, NoSQL은 "특정 용도에 맞춘 전문 도구"다. 캐시는 Redis, JSON형 데이터는 MongoDB, 대용량 로그는 Cassandra, 관계 탐색은 Neo4j처럼 **용도에 맞는 구조를 골라 쓰는 것**이 핵심이다. (용도별 정리는 아래 3번 참고)

### 1-3. 기타 유형

| 유형 | 설명 | 예시 |
|---|---|---|
| 계층형 (Hierarchical) | 트리 구조 | IBM IMS |
| 네트워크형 (Network) | 그래프 형태의 레코드 연결 | IDS, CODASYL |
| 객체지향 (OODBMS) | 객체 단위 저장 | ObjectDB, db4o |
| 시계열 (Time-series) | 시간 기반 데이터에 최적화 | InfluxDB, TimescaleDB, Prometheus |
| 검색 엔진 | 전문 검색(Full-text) | Elasticsearch, OpenSearch, Solr |
| 인메모리 | 메모리 상에서 처리 | SAP HANA, VoltDB, Redis |
| NewSQL | RDBMS의 ACID + NoSQL의 확장성 | CockroachDB, TiDB, Google Spanner |
| 벡터 DB | 임베딩 유사도 검색 (AI/RAG) | Pinecone, Milvus, Weaviate, pgvector |

## 2. RDBMS vs NoSQL 차이점

| 구분 | RDBMS | NoSQL |
|---|---|---|
| 데이터 모델 | 고정된 스키마를 가진 테이블(행/열) | Key-Value, Document, Column, Graph 등 여러 모델 |
| 스키마 | 미리 정의해야 하고 변경이 번거로움 | 유연함 (스키마리스에 가까움) |
| 관계 표현 | 키(PK/FK)와 JOIN으로 테이블을 연결 | 문서 내장(embedding) 방식이 많고 JOIN은 약하거나 없음 |
| 트랜잭션 | ACID를 완전히 보장 | 일부 제품은 완화된 일관성(eventual consistency) 사용. ACID를 지원하는 NoSQL도 있음 |
| 확장 방식 | 주로 스케일 업(서버 사양 증설) | 스케일 아웃(노드를 늘려 분산) 중심 |
| 쿼리 언어 | 표준 SQL | 제품마다 다름 (MongoDB: MQL, Neo4j: Cypher 등) |
| 생태계 | 오래되어 커뮤니티와 지원이 풍부 | 상대적으로 작은 편 |

> "RDBMS는 ACID, NoSQL은 비ACID"는 일반적인 경향일 뿐 절대적인 구분이 아니다.

## 3. 사용처 (언제 어떤 DB를 쓰는가)

| 구분 | 언제 사용하는가 | 예시 | 대표 제품 |
|---|---|---|---|
| RDBMS | 정형 데이터, 데이터 간 관계가 명확, 트랜잭션·무결성이 중요 | 은행/결제, 주문·재고, ERP, 회원 관리 | PostgreSQL, MySQL, Oracle |
| NoSQL (Key-Value) | 빠른 읽기/쓰기, 캐시, 세션 | 캐시, 세션 저장, 실시간 랭킹 | Redis |
| NoSQL (Document) | 스키마가 자주 바뀌는 JSON형 데이터 | 콘텐츠 관리, 상품 카탈로그, 로그 | MongoDB |
| NoSQL (Column) | 대용량 쓰기, 분산 확장 | IoT 데이터, 대규모 이벤트 로그 | Cassandra, DynamoDB |
| NoSQL (Graph) | 관계 탐색이 핵심 | SNS 친구 추천, 사기 탐지 | Neo4j |
| 시계열 | 로그/메트릭 시계열 | 서버 모니터링 | InfluxDB, TimescaleDB |
| 검색 엔진 | 전문 검색 | 상품·문서 검색 | Elasticsearch |
| 벡터 DB | AI 임베딩 유사도 검색 | RAG, 추천 | Pinecone, Milvus, pgvector |

> 실무에서는 둘 중 하나만 쓰기보다 함께 쓰는 경우가 많다. 예: 주문은 PostgreSQL, 캐시는 Redis.

> 참고: 이 노트는 일반적인 분류 지식과 아래 출처를 바탕으로 정리한 것이며, 제품별 최신 버전·라이선스 정책은 공식 문서에서 확인할 것.

## 출처
- [OpenLogic - RDBMS vs. NoSQL](https://www.openlogic.com/blog/rdbms-vs-nosql)
- [IBM - SQL vs. NoSQL](https://www.ibm.com/think/topics/sql-vs-nosql)
- [DEV Community - RDBMS vs NoSQL](https://dev.to/fauna/rdbms-vs-nosql-whats-the-difference-193o)
- [Rackspace - Properties of RDBMSs and NoSQL Databases](https://docs.rackspace.com/docs/properties-of-rdbmss-and-nosql-databases)
- [TutorialsPoint - NoSQL vs RDBMS](https://www.tutorialspoint.com/article/difference-between-nosql-and-rdbms)
