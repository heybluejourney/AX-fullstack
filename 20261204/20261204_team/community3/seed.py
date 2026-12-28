"""community3 시드 데이터 스크립트.

누가, 언제, 몇 번 실행해도 같은 데이터가 들어가도록 다음을 지킨다.
  1. 고정 시드(SEED=20261204)의 전용 난수 생성기(random.Random)만 사용한다.
  2. 현재 시각(now) 대신 고정 기준 시각(BASE_TIME)에서 날짜를 계산한다.
  3. id를 직접 지정해서 넣는다 (시퀀스 상태와 무관).
  4. 실행할 때마다 테이블을 DROP 후 재생성하고, 한 트랜잭션으로 넣는다.
     → 중간에 실패하면 전부 롤백되어 '반쯤 들어간' 상태가 남지 않는다.

실행:  python seed.py
"""
import random
from datetime import datetime, timedelta

from db import DB_NAME, apply_schema, connect, ensure_database

SEED = 20261204
BASE_TIME = datetime(2026, 1, 1, 9, 0, 0)

N_USERS = 30
N_POSTS = 300
N_COMMENTS = 300

SURNAMES = ["김", "이", "박", "최", "정", "강", "조", "윤", "장", "임"]
GIVEN = ["민준", "서연", "도윤", "하은", "시우", "지유", "주원", "서윤", "예준", "수아",
         "지호", "하린", "준우", "지아", "건우"]
# default(id=1)는 schema.sql 에서 생성. 아래는 id 2부터 순서대로 추가된다.
CATEGORIES = ["자유게시판", "질문", "후기", "정보공유"]
# 글의 성격(제목 꼬리) → 카테고리. 목록에 없으면 default(id=1)
CATEGORY_BY_TAIL = {
    "추천합니다": "정보공유", "질문 있어요": "질문", "후기 남깁니다": "후기",
    "정보 공유": "정보공유", "같이 하실 분": "자유게시판",
    "어떻게 생각하세요?": "자유게시판", "꿀팁 정리": "정보공유", "처음 해봤어요": "후기",
}
TOPICS = ["맛집", "여행", "운동", "독서", "영화", "개발", "게임", "음악", "반려동물", "자취"]
TITLE_TAILS = ["추천합니다", "질문 있어요", "후기 남깁니다", "정보 공유", "같이 하실 분",
               "어떻게 생각하세요?", "꿀팁 정리", "처음 해봤어요"]
COMMENT_TEXTS = ["좋은 정보 감사합니다!", "저도 같은 생각이에요.", "공감합니다 👍",
                 "자세한 후기 고마워요.", "다음 글도 기대할게요.", "저는 조금 다르게 생각해요.",
                 "참고할게요!", "궁금했는데 덕분에 해결했어요."]


def category_id_of(title: str) -> int:
    """제목 '[주제] 꼬리 #번호' 의 꼬리로 카테고리 id를 정한다 (난수 미사용 → 결정적)."""
    tail = title.split("] ", 1)[1].rsplit(" #", 1)[0]
    name = CATEGORY_BY_TAIL.get(tail)
    return CATEGORIES.index(name) + 2 if name else 1


def generate_data():
    """(users, posts, comments) 튜플 리스트를 결정적으로 생성한다."""
    rng = random.Random(SEED)

    # 유저: 하루에 1명씩 가입
    users = []
    for i in range(1, N_USERS + 1):
        nickname = rng.choice(SURNAMES) + rng.choice(GIVEN)
        users.append((
            i,
            f"user{i:02d}",
            f"user{i:02d}@community3.test",
            nickname,
            BASE_TIME + timedelta(days=i - 1),
        ))

    # 게시물: 모든 유저 가입 이후(BASE+30일)부터 약 1시간 간격으로 작성
    post_start = BASE_TIME + timedelta(days=N_USERS)
    posts = []
    for j in range(1, N_POSTS + 1):
        user_id = rng.randint(1, N_USERS)
        topic = rng.choice(TOPICS)
        title = f"[{topic}] {rng.choice(TITLE_TAILS)} #{j}"
        content = f"{topic}에 관한 {j}번째 게시글입니다. 작성자 user{user_id:02d}."
        view_count = rng.randint(0, 500)
        created_at = post_start + timedelta(hours=j - 1, minutes=rng.randint(0, 59))
        posts.append((j, user_id, title, content, view_count, created_at))

    # 댓글: 임의의 게시물에, 해당 게시물 작성 1분~24시간 후에 작성
    comments = []
    for k in range(1, N_COMMENTS + 1):
        post_id = rng.randint(1, N_POSTS)
        user_id = rng.randint(1, N_USERS)
        content = f"{rng.choice(COMMENT_TEXTS)} (댓글 #{k})"
        created_at = posts[post_id - 1][5] + timedelta(minutes=rng.randint(1, 1440))
        comments.append((k, post_id, user_id, content, created_at))

    return users, posts, comments


GENDERS = ["M", "F"]


def generate_genders() -> dict[int, str]:
    """유저 id → 성별. (마이그레이션 001)

    generate_data()의 rng를 같이 쓰면 그 뒤에 뽑는 게시물·댓글 값이 전부 바뀌므로
    별도 시드의 전용 생성기를 써서 기존 데이터와 검산 지문을 그대로 유지한다.
    """
    rng = random.Random(SEED + 1)
    return {i: rng.choice(GENDERS) for i in range(1, N_USERS + 1)}


def seed() -> None:
    created = ensure_database()
    print(f"[1/4] DB '{DB_NAME}' {'생성 완료' if created else '이미 존재 → 재사용'}")

    users, posts, comments = generate_data()
    genders = generate_genders()

    with connect() as conn:  # with 블록 = 하나의 트랜잭션 (예외 시 자동 롤백)
        applied = apply_schema(conn)
        print(f"[2/4] 스키마(users, posts_category, posts, comments) 재생성 + 마이그레이션 {len(applied)}개 적용 완료")

        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO posts_category (id, name) VALUES (%s, %s)",
                [(i, name) for i, name in enumerate(CATEGORIES, start=2)])
            cur.executemany(
                "INSERT INTO users (id, username, email, nickname, created_at, gender) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                [u + (genders[u[0]],) for u in users])
            cur.executemany(
                "INSERT INTO posts (id, user_id, category_id, title, content, view_count, "
                "created_at) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                [(p[0], p[1], category_id_of(p[2]), *p[2:]) for p in posts])
            cur.executemany(
                "INSERT INTO comments (id, post_id, user_id, content, created_at) "
                "VALUES (%s, %s, %s, %s, %s)", comments)

            # id를 직접 넣었으므로 IDENTITY 시퀀스를 마지막 값으로 맞춰둔다
            for table in ("users", "posts", "comments", "posts_category"):
                cur.execute(
                    f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
                    f"(SELECT MAX(id) FROM {table}))")
        print("[3/4] 시드 데이터 입력 및 커밋 완료")

    print("[4/4] 검산 실행")
    import verify
    ok = verify.run()
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    seed()
