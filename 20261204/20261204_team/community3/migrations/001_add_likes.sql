-- 마이그레이션 001: 좋아요(likes) 테이블 추가
-- 기존 데이터는 건드리지 않으며, 여러 번 실행해도 안전하다(IF NOT EXISTS).

CREATE TABLE IF NOT EXISTS likes (
    post_id     INTEGER   NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    user_id     INTEGER   NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at  TIMESTAMP NOT NULL DEFAULT LOCALTIMESTAMP(0),
    -- 같은 사람이 같은 글에 한 번만: (post_id, user_id) 복합 PK 로 중복 차단
    PRIMARY KEY (post_id, user_id)
);

-- "이 유저가 누른 좋아요" 조회용 (post_id 기준 조회는 PK 가 커버)
CREATE INDEX IF NOT EXISTS idx_likes_user_id ON likes(user_id);
