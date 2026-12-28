from q import q, conn

# 0. 회원 테이블 준비
q("DROP TABLE IF EXISTS member")
q("CREATE TABLE member (id text PRIMARY KEY, pw text, name text)")
q("INSERT INTO member VALUES ('kim', '1234', '김철수'), ('lee', 'abcd', '이영희'), ('admin', 'admin!@#', '관리자')")


# 1. 위험한 로그인 : 입력값을 SQL 문자열에 그대로 이어 붙임
def login_bad(id, pw):
    sql = f"SELECT name FROM member WHERE id = '{id}' AND pw = '{pw}'"
    print(sql)                      # 실제로 DB에 가는 SQL 확인
    q(sql)

login_bad("kim", "1234")
login_bad("admin' --", "아무거나") # 해킹 성공 '--' 주석처리를 넣어서 공격한 것
login_bad("' OR '1'='1' --", "") # 사용자 목록도 다 확인됨
login_bad("' UNION SELECT pw FROM member --", "")

"""
sql = f"SELECT name FROM member WHERE id = 'admin' --' AND pw = ''" 
 -- 이건 주석처리를 뜻하는 sql 구문으로 해석 >
  : AND 아래 구문이 주석처리됨(패스) 

즉 이건 admin 인 경우에 로그인 비번 없이도 성공시킴
sql = f"SELECT name FROM member WHERE id = 'admin' " 

"""

def login(id, pw):
    # sql = f"SELECT name FROM member WHERE id = '{id}' AND pw = '{pw}'"
    rows = conn.execute(f"SELECT name FROM member WHERE id = %s AND pw =%s", (id, pw)).fetchall()
    print(rows)                      # 실제로 DB에 가는 SQL 확인
    # q(sql)

login("admin' --", "해킹")
