import os
from dotenv import load_dotenv
import psycopg

# .env 파일에서 환경 변수 로드
load_dotenv()

conn = psycopg.connect(
    host=os.getenv("PGHOST", "localhost"),
    dbname=os.getenv("PGDATABASE", "postgres"),
    user=os.getenv("PGUSER", "postgres"),
    password=os.getenv("PGPASSWORD"),
    autocommit=True
)


def q(sql):
    try:
        cur = conn.execute(sql)
        if cur.description:                          # SELECT → 결과 출력
            print([c.name for c in cur.description])
            for row in cur.fetchall():
                print(row)
        else:                                        # INSERT, UPDATE, CREATE ... → 실행 결과
            print(cur.statusmessage)
    except Exception as e:
        conn.rollback()                              # 에러 난 트랜잭션 정리 → 다음 쿼리 정상 실행
        print("에러:", e)


# 사용 예 (python q.py 로 직접 실행할 때만 동작, 다른 파일에서 import 할 때는 실행 안 됨)
if __name__ == "__main__":
    q("SELECT * FROM student")
