from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List
import uuid

app = FastAPI(
    title="단어장 API",
    description="단어와 뜻을 저장하고, 목록을 조회하며, 삭제할 수 있는 API입니다.",
    version="1.0.0",
)

# ---------------------------------------------------------
# 요청/응답 스키마
# ---------------------------------------------------------
class WordBase(BaseModel):
    word: str
    meaning: str


class WordCreate(WordBase):
    pass


class Word(WordBase):
    id: str


# ---------------------------------------------------------
# 인메모리 데이터 저장소 (실제 서비스에서는 DB 사용)
# ---------------------------------------------------------
words_db: dict[str, Word] = {}


# ---------------------------------------------------------
# API 엔드포인트
# ---------------------------------------------------------
@app.post("/words/", response_model=Word, status_code=201, summary="단어 저장")
def create_word(word_create: WordCreate):
    """새로운 단어와 뜻을 저장합니다."""
    word_id = str(uuid.uuid4())
    word = Word(id=word_id, **word_create.model_dump())
    words_db[word_id] = word
    return word


@app.get("/words/", response_model=List[Word], summary="단어 목록 조회")
def list_words():
    """저장된 모든 단어 목록을 조회합니다."""
    return list(words_db.values())


@app.delete("/words/{word_id}", status_code=204, summary="단어 삭제")
def delete_word(word_id: str):
    """ID로 단어를 삭제합니다."""
    if word_id not in words_db:
        raise HTTPException(status_code=404, detail="단어를 찾을 수 없습니다.")
    del words_db[word_id]
    return None