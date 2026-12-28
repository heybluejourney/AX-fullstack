"""
routers/users.py : 유저(회원) API

  POST   /users          회원가입     (비밀번호는 해시로 저장, 아이디·이메일 중복이면 409)
  POST   /users/login    비밀번호 확인 (맞으면 200, 틀리면 401)
  GET    /users          유저 목록
  GET    /users/{id}     유저 1명
  DELETE /users/{id}     유저 삭제    (그 유저의 게시물·댓글도 ON DELETE CASCADE 로 같이 삭제)

APIRouter 란?
  FastAPI 앱(app)의 "작은 조각". 여기서 만든 router 를 main.py 에서 app.include_router(router) 로 붙인다.
  prefix="/users" 를 주면 이 파일의 모든 주소 앞에 /users 가 자동으로 붙는다.

[사용 라이브러리] fastapi (0.165.1), SQLAlchemy (2.1.9) — 설명은 main.py / database.py 상단 참고
"""

# ── 외부 라이브러리 ─────────────────────────────
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

# ── 우리 프로젝트 파일 ──────────────────────────
from ..database import get_db           # .. : 한 단계 위 폴더(app)의 database.py
from ..models import User
from ..schemas import ErrorRead, UserCreate, UserLogin, UserRead
from ..security import hash_password, verify_password

router = APIRouter(prefix="/users", tags=["users"])

NOT_FOUND = {404: {"model": ErrorRead, "description": "해당 id 의 유저가 없음"}}


@router.post(
    "",  # prefix 와 합쳐져서 최종 주소는 /users
    summary="회원가입",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"model": ErrorRead, "description": "아이디 또는 이메일 중복"}},
)
def create_user(payload: UserCreate, db: Session = Depends(get_db)):
    """
    새 유저를 만듭니다. 비밀번호는 **해시로 바꿔서** `password_hash` 컬럼에 저장하고, 응답에는 포함하지 않습니다.

    - 아이디나 이메일이 이미 있으면 **409 Conflict**
    """
    # or_(A, B) : SQL 의 WHERE A OR B
    dup = db.execute(
        select(User).where(or_(User.username == payload.username, User.email == payload.email))
    ).scalar_one_or_none()  # 결과가 0개면 None, 1개면 그 객체 (2개 이상이면 에러)
    if dup is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "이미 사용 중인 아이디 또는 이메일입니다")

    user = User(
        username=payload.username,
        email=payload.email,
        password_hash=hash_password(payload.password),  # 원문 대신 해시 저장
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user  # UserRead 에는 password_hash 필드가 없으므로 응답에서 자동으로 빠진다


@router.post(
    "/login",
    summary="비밀번호 확인 (간단 로그인)",
    response_model=UserRead,
    responses={401: {"model": ErrorRead, "description": "아이디 또는 비밀번호 불일치"}},
)
def login(payload: UserLogin, db: Session = Depends(get_db)):
    """
    아이디·비밀번호가 맞는지 확인합니다. 맞으면 유저 정보를, 틀리면 **401** 을 돌려줍니다.

    ※ 토큰(JWT) 발급은 하지 않는 단순 확인용입니다.
    """
    user = db.execute(select(User).where(User.username == payload.username)).scalar_one_or_none()
    # 아이디가 없을 때와 비밀번호가 틀릴 때 같은 메시지를 준다
    # → "이 아이디는 존재한다" 는 정보를 공격자에게 흘리지 않기 위해
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "아이디 또는 비밀번호가 올바르지 않습니다")
    return user


@router.get("", summary="유저 목록", response_model=list[UserRead])
def list_users(
    # Query(ge=, le=) : 주소 뒤 ?skip=0&limit=20 값의 범위 검사 (ge: 이상, le: 이하)
    skip: int = Query(0, ge=0, description="건너뛸 개수 (페이지 계산용)"),
    limit: int = Query(20, ge=1, le=100, description="가져올 최대 개수"),
    db: Session = Depends(get_db),
):
    """유저를 가입 순으로 돌려줍니다. `skip`/`limit` 으로 페이지를 나눌 수 있습니다 (SQL 의 OFFSET / LIMIT)."""
    stmt = select(User).order_by(User.id).offset(skip).limit(limit)
    return db.execute(stmt).scalars().all()


@router.get("/{user_id}", summary="유저 1명 조회", response_model=UserRead, responses=NOT_FOUND)
def get_user(user_id: int, db: Session = Depends(get_db)):
    """id 로 유저 1명을 조회합니다. 없으면 **404**."""
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "유저가 없습니다")
    return user


@router.delete(
    "/{user_id}", summary="유저 삭제", status_code=status.HTTP_204_NO_CONTENT, responses=NOT_FOUND
)
def delete_user(user_id: int, db: Session = Depends(get_db)):
    """
    유저를 삭제합니다. 그 유저가 쓴 **게시물과 댓글도 함께 삭제**됩니다.

    - DB 의 외래키 `ON DELETE CASCADE` 가 하위 행을 지운다 (ORM 은 DELETE 1번만 보냄 — `passive_deletes=True`)
    """
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "유저가 없습니다")
    db.delete(user)
    db.commit()
