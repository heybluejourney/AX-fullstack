"""API 요청/응답 모델 (Pydantic)."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

# 성별: 'M' = 남성, 'F' = 여성, None = 미입력 (마이그레이션 001)
Gender = Literal["M", "F"]


# ---------- 유저 ----------
class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=30)
    email: str = Field(max_length=100, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    nickname: str = Field(min_length=1, max_length=30)
    gender: Gender | None = None


class User(BaseModel):
    id: int
    username: str
    email: str
    nickname: str
    gender: Gender | None = None
    created_at: datetime


class UserDetail(User):
    post_count: int
    comment_count: int


# ---------- 카테고리 ----------
class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=50)


class Category(BaseModel):
    id: int
    name: str


# ---------- 게시물 ----------
class PostCreate(BaseModel):
    user_id: int
    category_id: int | None = Field(default=None, description="미지정 시 default 카테고리")
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1)


class PostUpdate(BaseModel):
    category_id: int | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    content: str | None = Field(default=None, min_length=1)


class Post(BaseModel):
    id: int
    user_id: int
    author: str
    category_id: int
    category: str
    title: str
    content: str
    view_count: int
    comment_count: int
    like_count: int
    created_at: datetime


# ---------- 댓글 ----------
class CommentCreate(BaseModel):
    user_id: int
    content: str = Field(min_length=1)


class Comment(BaseModel):
    id: int
    post_id: int
    user_id: int
    author: str
    content: str
    created_at: datetime
    is_deleted: bool = False
    deleted_at: datetime | None = None


class LikeCreate(BaseModel):
    user_id: int


class LikeResult(BaseModel):
    post_id: int
    user_id: int
    like_count: int


class PostDetail(Post):
    comments: list[Comment]


# ---------- 신고 ----------
class ReportReason(BaseModel):
    code: str
    label: str


class ReportCreate(BaseModel):
    user_id: int = Field(description="신고하는 유저 id")
    reason_code: str = Field(description="신고 항목 코드 (GET /report-reasons 참고)",
                             examples=["ABUSE"])
    detail: str | None = Field(default=None, max_length=500,
                               description="상세 내용 (신고 항목이 OTHER 이면 필수)")


class Report(BaseModel):
    id: int
    post_id: int
    user_id: int
    reporter: str
    reason_code: str
    reason_label: str
    detail: str | None
    created_at: datetime


# ---------- 공통 ----------
class Page(BaseModel):
    total: int
    page: int
    size: int
    items: list


class UserPage(Page):
    items: list[User]


class PostPage(Page):
    items: list[Post]


class Stats(BaseModel):
    users: int
    posts: int
    comments: int          # 전체 댓글 행 수 (숨김 포함)
    visible_comments: int  # 화면에 보이는 댓글
    hidden_comments: int   # 숨김(soft delete) 댓글


class CheckItem(BaseModel):
    group: str
    name: str
    actual: str | int | bool | None
    expected: str | int | bool | None
    ok: bool


class VerifyResult(BaseModel):
    passed: int
    total: int
    all_ok: bool
    checks: list[CheckItem]
