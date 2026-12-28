from fastapi import APIRouter, HTTPException, status
from .schemas import Word, WordCreate, WordList
from .database import word_db

# ---------------------------------------------------------
# 라우터: /words 경로로 오는 요청을 처리하는 엔드포인트 모음
# APIRouter를 사용하면 main.py에서 라우트를 분리해서 관리할 수 있습니다.
# (강사님 수업 다이어그램의 "routers/orders.py"와 같은 역할)
# ---------------------------------------------------------

router = APIRouter(prefix="/words", tags=["words"])


@router.post(
    "/",
    response_model=Word,
    status_code=status.HTTP_201_CREATED,
    summary="단어 저장",
)
def create_word(word_create: WordCreate):
    """
    POST /words/
    클라이언트가 보낸 단어와 뜻을 저장합니다.
    - 요청 본문: {"word": "apple", "meaning": "사과"}
    - 응답: 생성된 단어 객체 (id 포함), 상태 코드 201
    """
    return word_db.create(word_create.word, word_create.meaning)


@router.get(
    "/",
    response_model=WordList,
    summary="단어 목록 조회",
)
def list_words():
    """
    GET /words/
    저장된 모든 단어를 조회합니다.
    - 응답: {"words": [...], "count": N}
    """
    words = word_db.list_all()
    return WordList(words=words, count=len(words))


@router.delete(
    "/{word_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="단어 삭제",
)
def delete_word(word_id: str):
    """
    DELETE /words/{word_id}
    ID로 특정 단어를 삭제합니다.
    - 단어 없으면 404 에러 반환
    - 삭제 성공하면 204 No Content (응답 본문 없음)
    """
    if not word_db.delete(word_id):
        raise HTTPException(status_code=404, detail="단어를 찾을 수 없습니다.")
    return None