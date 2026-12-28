from typing import Dict, Optional
from .schemas import Word
import uuid


# ---------------------------------------------------------
# 데이터베이스 레이어 (DB 역할 대신 메모리 딕셔너리 사용)
# 실제 서비스에서는 SQLAlchemy 등으로 PostgreSQL/MySQL에 연결합니다.
# ---------------------------------------------------------

class WordDatabase:
    """단어 CRUD를 처리하는 데이터베이스 클래스"""

    def __init__(self):
        # _db: { word_id: Word 객체 } 형태의 인메모리 저장소
        self._db: Dict[str, Word] = {}

    def create(self, word: str, meaning: str) -> Word:
        """새 단어를 생성해서 저장하고 반환"""
        word_id = str(uuid.uuid4())  # 랜덤 고유 ID 생성 (예: "a1b2c3d4...")
        new_word = Word(id=word_id, word=word, meaning=meaning)
        self._db[word_id] = new_word   # 딕셔너리에 저장
        return new_word

    def list_all(self) -> list[Word]:
        """저장된 모든 단어를 리스트로 반환"""
        return list(self._db.values())

    def get(self, word_id: str) -> Optional[Word]:
        """ID로 특정 단어를 조회 (없으면 None)"""
        return self._db.get(word_id)

    def delete(self, word_id: str) -> bool:
        """ID로 단어를 삭제. 성공하면 True, 없으면 False"""
        if word_id not in self._db:
            return False
        del self._db[word_id]
        return True

    def count(self) -> int:
        """저장된 단어 개수 반환"""
        return len(self._db)


# 싱글톤 인스턴스: 앱 전체에서 하나의 DB 인스턴스를 공유
word_db = WordDatabase()