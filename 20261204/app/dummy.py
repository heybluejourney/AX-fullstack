"""
dummy.py : 백업 실습용 더미 데이터 넣기 (유저 5명 · 게시물 40개 · 댓글 50개)

실행 방법 (20261204 폴더에서):
    python -m app.dummy

  ⚠️ 실행하면 community 스키마의 기존 데이터를 모두 지우고(TRUNCATE) 새로 넣는다.
     → 실행 후 개수가 항상 정확히 유저 5 · 게시물 40 · 댓글 50 이 된다.

백업 실습에 맞춘 점
  - random.seed(42) 로 난수를 고정 → 몇 번을 실행해도 "똑같은" 데이터가 들어간다.
    백업 → 삭제 → 복원 후에 원래 데이터와 같은지 비교하기 쉽다.
  - 작성 시각(created_at)을 최근 30일에 흩어 놓아서 날짜별 조회·부분 백업도 연습할 수 있다.

[사용 라이브러리] SQLAlchemy (2.1.9) — 설명은 database.py 상단 참고
  ※ random, datetime 은 파이썬 기본 내장 모듈
    - random   : 난수 (choice: 리스트에서 하나 고르기, randint: 정수 범위에서 하나 고르기)
    - datetime : 날짜·시각 계산 (timedelta: 시간 간격, 예: 3일 전)
"""

# ── 기본 내장 모듈 ──────────────────────────────
import random
from datetime import datetime, timedelta

# ── 외부 라이브러리 ─────────────────────────────
from sqlalchemy import func, select

# ── 우리 프로젝트 파일 ──────────────────────────
from .database import SessionLocal, engine
from .models import Comment, Post, User
from .security import hash_password
from .seed import SAMPLE_PASSWORD, create_tables, reset_data

N_USERS, N_POSTS, N_COMMENTS = 5, 40, 50

USERS = [
    ("gina", "gina@example.com"),
    ("minsu", "minsu@example.com"),
    ("yuna", "yuna@example.com"),
    ("jihoon", "jihoon@example.com"),
    ("sora", "sora@example.com"),
]

# 제목 = 주제 + 말머리 조합으로 40개를 만든다
TOPICS = ["FastAPI", "SQLAlchemy", "PostgreSQL", "pg_dump", "백업", "인덱스", "N+1 문제", "Docker",
          "Git", "Pydantic", "트랜잭션", "정규화"]
TITLE_FORMS = ["{} 질문 있어요", "{} 정리해 봤습니다", "{} 실습 후기", "{} 할 때 주의할 점", "{} 추천 자료 공유"]
CONTENTS = [
    "오늘 실습하면서 헷갈렸던 부분을 정리했습니다.",
    "에러가 나서 한참 헤맸는데 원인은 오타였어요.",
    "공식 문서를 읽어 보니 생각보다 옵션이 많네요.",
    "다들 이 부분 어떻게 하시는지 궁금합니다.",
    "직접 해 보니까 개념이 확실히 이해됐어요.",
]
COMMENTS = ["좋은 글 감사합니다!", "저도 같은 문제 겪었어요", "덕분에 해결했습니다", "정리 깔끔하네요",
            "혹시 예제 코드도 볼 수 있을까요?", "다음 글도 기대할게요", "공식 문서 링크 남겨 드려요",
            "이 방법도 있어요: 옵션을 바꿔 보세요"]


def make_dummy() -> None:
    random.seed(42)  # 난수 시드 고정 → 매번 같은 결과
    now = datetime.now().replace(microsecond=0)

    with SessionLocal() as db:
        # 1) 유저 5명 (해시 계산은 느리므로 1번만 하고 같이 쓴다 — 연습용)
        pw = hash_password(SAMPLE_PASSWORD)
        users = [
            User(username=u, email=e, password_hash=pw, created_at=now - timedelta(days=30))
            for u, e in USERS
        ]
        db.add_all(users)

        # 2) 게시물 40개 — 작성자·작성 시각을 무작위로
        posts = []
        for i in range(N_POSTS):
            created = now - timedelta(days=random.randint(0, 29), minutes=random.randint(0, 1439))
            posts.append(Post(
                author=random.choice(users),
                title=random.choice(TITLE_FORMS).format(TOPICS[i % len(TOPICS)]),
                content=random.choice(CONTENTS),
                view_count=random.randint(0, 300),
                created_at=created,
                updated_at=created,
            ))
        db.add_all(posts)

        # 3) 댓글 50개 — 어느 글에 달릴지 무작위 (댓글 0개인 글도 생긴다)
        for _ in range(N_COMMENTS):
            post = random.choice(posts)
            db.add(Comment(
                post=post,
                author=random.choice(users),
                content=random.choice(COMMENTS),
                # 댓글은 글보다 나중에 달린다 (글 작성 후 0~48시간 사이, 단 현재 시각을 넘지 않게)
                created_at=min(post.created_at + timedelta(minutes=random.randint(1, 2880)), now),
            ))

        db.commit()  # INSERT users → posts → comments

        # 4) 개수 확인 : select(func.count()).select_from(테이블) == SELECT COUNT(*) FROM 테이블
        counts = {m.__tablename__: db.scalar(select(func.count()).select_from(m)) for m in (User, Post, Comment)}
        print(f"더미 데이터 입력 완료 : {counts}  (비밀번호: {SAMPLE_PASSWORD})")


if __name__ == "__main__":
    engine.echo = False  # 수백 줄의 INSERT 로그가 찍히지 않게 이 스크립트에서만 SQL 출력을 끈다
    create_tables()
    reset_data()         # 기존 데이터 비우고 id 도 1부터
    make_dummy()
