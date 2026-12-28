-- 001: users 테이블에 성별(gender) 컬럼 추가
-- 'M' = 남성, 'F' = 여성, NULL = 미입력
-- 여러 번 실행해도 안전하도록(멱등) 작성했다.

ALTER TABLE users ADD COLUMN IF NOT EXISTS gender CHAR(1);

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'users_gender_check') THEN
        ALTER TABLE users ADD CONSTRAINT users_gender_check CHECK (gender IN ('M', 'F'));
    END IF;
END $$;
