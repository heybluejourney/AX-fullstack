from fastapi import FastAPI
from .words_router import router

# ---------------------------------------------------------
# FastAPI 앱 진입점 (WAS 역할)
# 강사님 수업 다이어그램의 "main.py < app = FastAPI()" 에 해당합니다.
# 이 파일은 라우터(words_router)를 포함시켜 앱을 완성합니다.
# ---------------------------------------------------------

app = FastAPI(
    title="단어장 API (Router 분리)",
    description="단어와 뜻을 저장하고, 목록을 조회하며, 삭제할 수 있는 API입니다.",
    version="1.0.0",
)

# words_router에 정의된 /words/* 엔드포인트를 앱에 등록
# 이제 http://127.0.0.1:8000/words/ 로 요청이 오면 라우터가 처리합니다.
app.include_router(router)