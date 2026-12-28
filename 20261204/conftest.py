# conftest.py : pytest 가 테스트 전에 자동으로 읽는 설정 파일.
# 내용이 비어 있어도, 이 파일이 있는 폴더(20261204)를 pytest 가 import 경로(sys.path)에 넣어 준다.
# → 저장소 루트에서 `pytest 20261204/tests` 로 실행해도 `from app.main import app` 이 동작한다.
