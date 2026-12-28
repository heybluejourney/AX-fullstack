# 3) 데이터 정제·이관 SQL

정제·이관 SQL은 [sql/](../sql/) 폴더에 있는 아래 4개 파일입니다. 실행 순서대로 정리했습니다.


- 리포트 쿼리인 [sql/reports.sql](../sql/reports.sql)은 4) R1~R7 산출물에 해당합니다.
- 4개 파일을 직접 하나씩 실행할 필요는 없습니다. mission 폴더에서 `python refine.py`를 실행하면 [refine.py](../refine.py)가 이 순서대로 한 번에 실행합니다(중간에 실패하면 전부 되돌림).
