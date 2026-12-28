-- ============================================================
-- crawling 데이터베이스 테이블 설계 (quotes.toscrape.com 명언 데이터)
--
-- CSV 한 줄에 "명언 + 작가 + 태그 여러 개"가 같이 들어있지만,
-- DB 에서는 중복을 줄이고 검색하기 쉽도록 4개의 테이블로 나눈다. (정규화)
--
--   authors (작가)  1 ──< quotes (명언) >──< quote_tags >── tags (태그)
--
--   - 작가 1명은 명언 여러 개를 가질 수 있다       → quotes.author_id 로 연결 (1:N)
--   - 명언 1개에 태그 여러 개, 태그 1개에 명언 여러 개 → quote_tags 연결 테이블 (N:M)
--
-- 컬럼 타입은 check_csv.py 검사 결과(최대 길이)를 근거로 정했다.
--   text 최대 1084자 → 길이 제한 없는 TEXT
--   author 최대 22자 → VARCHAR(100) (여유 있게)
--   tag    최대 31자 → VARCHAR(50)
--
-- IF NOT EXISTS: 테이블이 이미 있으면 에러 없이 건너뜀 → 여러 번 실행해도 안전
-- ============================================================

-- 작가 테이블
CREATE TABLE IF NOT EXISTS authors (
    author_id  SERIAL       PRIMARY KEY,        -- SERIAL: 1, 2, 3 ... 자동으로 증가하는 번호
    name       VARCHAR(100) NOT NULL UNIQUE,    -- NOT NULL: 빈 값 금지 / UNIQUE: 같은 이름 중복 금지
    url        TEXT                             -- 작가 소개 페이지 주소 (selenium CSV 에는 없어서 NULL 허용)
);

-- 명언 테이블
CREATE TABLE IF NOT EXISTS quotes (
    quote_id   SERIAL  PRIMARY KEY,
    text       TEXT    NOT NULL UNIQUE,         -- 같은 명언이 두 번 들어가지 않도록 UNIQUE
    -- REFERENCES: 외래키(FK). authors 테이블에 실제로 있는 author_id 만 넣을 수 있음
    author_id  INTEGER NOT NULL REFERENCES authors(author_id),
    created_at TIMESTAMP NOT NULL DEFAULT now() -- DEFAULT now(): 값을 안 주면 저장 시각 자동 기록
);

-- 태그 테이블
CREATE TABLE IF NOT EXISTS tags (
    tag_id     SERIAL      PRIMARY KEY,
    name       VARCHAR(50) NOT NULL UNIQUE
);

-- 명언-태그 연결 테이블 (N:M 관계를 표현)
CREATE TABLE IF NOT EXISTS quote_tags (
    -- ON DELETE CASCADE: 명언(또는 태그)이 삭제되면 연결 정보도 같이 자동 삭제
    quote_id   INTEGER NOT NULL REFERENCES quotes(quote_id) ON DELETE CASCADE,
    tag_id     INTEGER NOT NULL REFERENCES tags(tag_id)     ON DELETE CASCADE,
    PRIMARY KEY (quote_id, tag_id)              -- 두 컬럼 조합이 기본키 → 같은 연결 중복 금지
);

-- 인덱스: 책의 "찾아보기"처럼 검색을 빠르게 해줌
-- 작가별 명언 조회(WHERE author_id = ?)를 자주 할 것이므로 미리 만들어 둔다.
CREATE INDEX IF NOT EXISTS idx_quotes_author_id ON quotes(author_id);
