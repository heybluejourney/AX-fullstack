-- 댓글 숨김(soft delete) 컬럼 추가
-- 이미 데이터가 들어 있는 DB를 그대로 둔 채 컬럼만 추가할 때 사용한다.
-- (python seed.py 를 다시 실행하면 schema.sql 로 재생성되므로 이 파일은 필요 없음)
--
-- 실행: python migrate.py  (트랜잭션은 migrate.py 가 관리하므로 BEGIN/COMMIT 을 넣지 않는다)
-- 여러 번 실행해도 안전하다 (IF NOT EXISTS / DROP CONSTRAINT IF EXISTS).

ALTER TABLE comments ADD COLUMN IF NOT EXISTS is_deleted BOOLEAN   NOT NULL DEFAULT FALSE;
ALTER TABLE comments ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMP NULL;

ALTER TABLE comments DROP CONSTRAINT IF EXISTS chk_comments_soft_delete;
ALTER TABLE comments ADD CONSTRAINT chk_comments_soft_delete CHECK (
    (is_deleted AND deleted_at IS NOT NULL) OR (NOT is_deleted AND deleted_at IS NULL)
);

CREATE INDEX IF NOT EXISTS idx_comments_post_visible ON comments(post_id) WHERE NOT is_deleted;
