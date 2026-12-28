"""
seed.py : 커뮤니티 예시 데이터 넣기 (유저 3명 · 게시물 4개 · 댓글 6개)

실행 방법 (20261204 폴더에서):
    python -m app.seed            # 예시 유저가 없을 때만 넣는다 (여러 번 실행해도 중복 안 됨)
    python -m app.seed --reset    # community 스키마의 데이터를 모두 지우고 새로 넣는다

  -m 옵션 : "app 패키지 안의 seed 모듈" 로 실행한다는 뜻.
            그래야 파일 안의 `from .database import ...` 같은 상대 import 가 동작한다.

이 파일에서 볼 것 : relationship 으로 객체끼리 연결만 해 두면 FK 값(author_id, post_id)을
                    직접 넣지 않아도 ORM 이 INSERT 순서와 id 를 알아서 채운다.

[사용 라이브러리] SQLAlchemy (2.1.9) — 설명은 database.py 상단 참고
  ※ sys 는 파이썬 기본 내장 모듈 (명령줄 인자 sys.argv 읽기용)
"""

# ── 기본 내장 모듈 ──────────────────────────────
import sys

# ── 외부 라이브러리 ─────────────────────────────
from sqlalchemy import select, text

# ── 우리 프로젝트 파일 ──────────────────────────
from .database import Base, SessionLocal, engine
from .models import COMMUNITY_SCHEMA, Comment, Post, User
from .security import hash_password

# 예시 유저 (비밀번호는 모두 같은 연습용 값)
SAMPLE_PASSWORD = "community1234"
SAMPLE_USERS = [
    ("gina", "gina@example.com"),
    ("minsu", "minsu@example.com"),
    ("yuna", "yuna@example.com"),
]


def create_tables() -> None:
    """스키마와 테이블이 없으면 만든다 (main.py 의 lifespan 과 같은 동작)."""
    with engine.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {COMMUNITY_SCHEMA}"))
        Base.metadata.create_all(conn)


def reset_data() -> None:
    """community 스키마의 모든 데이터를 지운다.

    TRUNCATE ... RESTART IDENTITY CASCADE
      - TRUNCATE         : DELETE 보다 빠르게 테이블을 통째로 비운다
      - RESTART IDENTITY : 자동 증가 번호(id)도 1부터 다시 시작
      - CASCADE          : FK 로 연결된 테이블도 함께 비운다
    """
    with engine.begin() as conn:
        conn.execute(text(
            f"TRUNCATE {COMMUNITY_SCHEMA}.comments, {COMMUNITY_SCHEMA}.posts, {COMMUNITY_SCHEMA}.users "
            "RESTART IDENTITY CASCADE"
        ))


def seed() -> None:
    # with SessionLocal() as db : 블록이 끝나면 세션을 자동으로 닫는다
    with SessionLocal() as db:
        names = [u for u, _ in SAMPLE_USERS]
        exists = db.execute(select(User).where(User.username.in_(names))).first()
        if exists:
            print("예시 유저가 이미 있어서 건너뜁니다. 새로 넣으려면: python -m app.seed --reset")
            return

        # 1) 유저 — 해시는 느리게 만든 계산이라 한 번만 만들어 같이 쓴다 (salt 가 같아지지만 예시 데이터라 괜찮음)
        pw = hash_password(SAMPLE_PASSWORD)
        gina, minsu, yuna = [User(username=u, email=e, password_hash=pw) for u, e in SAMPLE_USERS]

        # 2) 게시물 — author=gina 처럼 "객체" 를 넣으면 author_id 는 ORM 이 채운다
        p1 = Post(author=gina, title="커뮤니티 오픈했습니다", content="자유롭게 글 남겨 주세요 :)")
        p2 = Post(author=minsu, title="FastAPI 질문 있어요", content="Depends 는 정확히 언제 실행되나요?")
        p3 = Post(author=yuna, title="SQLAlchemy relationship 정리", content="back_populates 는 양쪽을 짝지어 줍니다.")
        p4 = Post(author=gina, title="N+1 문제 직접 확인해 보기", content="echo=True 로 SQL 개수를 세어 보세요.")

        # 3) 댓글 — post.comments 리스트에 append 해도 post_id 가 자동으로 연결된다
        p1.comments.append(Comment(author=minsu, content="축하합니다!"))
        p1.comments.append(Comment(author=yuna, content="자주 올게요"))
        p2.comments.append(Comment(author=gina, content="요청이 들어올 때마다 라우터 함수보다 먼저 실행돼요."))
        p2.comments.append(Comment(author=minsu, content="아하 감사합니다"))
        p3.comments.append(Comment(author=gina, content="정리 깔끔하네요!"))
        p4.comments.append(Comment(author=yuna, content="selectinload 쓰니까 SQL 이 2번으로 줄었어요"))

        # 유저만 add 해도 relationship 으로 연결된 게시물·댓글까지 같이 저장된다 (cascade="save-update" 기본값)
        db.add_all([gina, minsu, yuna])
        db.commit()  # INSERT users → posts → comments 순서로 실행

        print(f"예시 데이터 입력 완료 : 유저 {len(names)}명, 게시물 4개, 댓글 6개 (비밀번호: {SAMPLE_PASSWORD})")


if __name__ == "__main__":
    # 이 파일을 직접 실행했을 때만 아래가 동작 (다른 파일에서 import 할 때는 실행 안 됨)
    create_tables()
    if "--reset" in sys.argv:
        reset_data()
        print("community 데이터를 모두 지웠습니다.")
    seed()
