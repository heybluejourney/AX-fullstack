# 요청·응답 데이터 모델 (Pydantic)
from pydantic import BaseModel, EmailStr, Field


# ── users ──
class Address(BaseModel):
    city: str
    zipcode: str


class UserIn(BaseModel):
    name: str = Field(min_length=2, max_length=20)
    age: int = Field(ge=0, le=150)
    email: EmailStr
    password: str = Field(min_length=8)
    tags: list[str] = []
    address: Address | None = None


class UserOut(BaseModel):  # password 제외
    id: int
    name: str
    age: int
    email: EmailStr
    tags: list[str]
    address: Address | None


# ── products ──
class ProductIn(BaseModel):
    name: str = Field(min_length=1)
    price: int = Field(ge=0)
    stock: int = Field(default=0, ge=0)


class Product(ProductIn):
    id: int


# ── memos ──
class MemoIn(BaseModel):
    title: str = Field(min_length=1)
    body: str = ""


class Memo(MemoIn):
    id: int
    created_at: str


# ── todos ──
class TodoIn(BaseModel):
    title: str = Field(min_length=1)


class Todo(TodoIn):
    id: int
    done: bool = False


# ── words ── (단어장 API 전용 스키마)
class WordBase(BaseModel):
    word: str      # 영어 단어
    meaning: str   # 한국어 뜻


class WordCreate(WordBase):
    """POST 요청 시 클라이언트가 보내는 데이터 (id 없음)"""
    pass


class Word(WordBase):
    """서버가 클라이언트에게 반환하는 데이터 (서버 생성 id 포함)"""
    id: str


class WordList(BaseModel):
    """단어 목록 조회 응답 (단어 리스트 + 전체 개수)"""
    words: list[Word]
    count: int