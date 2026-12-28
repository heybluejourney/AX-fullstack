-- 주제: 온라인 서점
-- 문제 유형: 2번 — 관계·외래키 문제
-- (이 파일은 "잘못된" 설계입니다. 문제점을 찾아보세요!)

DROP TABLE IF EXISTS 결제 CASCADE;
DROP TABLE IF EXISTS 주문 CASCADE;
DROP TABLE IF EXISTS 도서 CASCADE;
DROP TABLE IF EXISTS 출판사 CASCADE;
DROP TABLE IF EXISTS 회원 CASCADE;

-- 1) 회원
CREATE TABLE 회원 (
    회원번호   SERIAL PRIMARY KEY,
    이름       VARCHAR(50)  NOT NULL,
    이메일     VARCHAR(100) NOT NULL UNIQUE,
    주문번호들 VARCHAR(200)              -- 예: '1,5,9'
);

-- 2) 출판사
CREATE TABLE 출판사 (
    출판사번호 SERIAL PRIMARY KEY,
    출판사명   VARCHAR(100) NOT NULL
);

-- 3) 도서
CREATE TABLE 도서 (
    도서번호   SERIAL PRIMARY KEY,
    제목       VARCHAR(200) NOT NULL,
    가격       INTEGER      NOT NULL,
    출판사번호 INTEGER                   -- 외래키 없음
);

-- 4) 주문
CREATE TABLE 주문 (
    주문번호 SERIAL PRIMARY KEY,
    회원번호 INTEGER NOT NULL,           -- 외래키 없음
    도서번호 INTEGER NOT NULL,           -- 주문 1건에 도서 1권만 가능
    수량     INTEGER NOT NULL,
    주문일   DATE    NOT NULL DEFAULT CURRENT_DATE
);

-- 5) 결제
CREATE TABLE 결제 (
    결제번호 SERIAL PRIMARY KEY,
    회원번호 INTEGER NOT NULL REFERENCES 회원(회원번호) ON DELETE CASCADE,
    주문번호 INTEGER NOT NULL REFERENCES 주문(주문번호) ON DELETE CASCADE,
    결제금액 INTEGER NOT NULL,
    결제일   DATE    NOT NULL DEFAULT CURRENT_DATE
);

-- ===== 샘플 데이터 =====
INSERT INTO 회원 (이름, 이메일, 주문번호들) VALUES
('김민수', 'minsu@test.com', '1,3'),
('이서연', 'seoyeon@test.com', '2');

INSERT INTO 출판사 (출판사명) VALUES ('한빛미디어'), ('길벗');

INSERT INTO 도서 (제목, 가격, 출판사번호) VALUES
('SQL 입문', 25000, 1),
('파이썬 기초', 30000, 2),
('데이터 모델링', 28000, 99);          -- 존재하지 않는 출판사

INSERT INTO 주문 (회원번호, 도서번호, 수량) VALUES
(1, 1, 1),
(2, 2, 1),
(1, 3, 2),
(777, 1, 1);                           -- 존재하지 않는 회원의 주문

INSERT INTO 결제 (회원번호, 주문번호, 결제금액) VALUES
(1, 1, 25000),
(2, 2, 30000),
(1, 3, 56000);

-- 회원 삭제 시 결제 내역까지 사라짐
-- DELETE FROM 회원 WHERE 회원번호 = 1;
