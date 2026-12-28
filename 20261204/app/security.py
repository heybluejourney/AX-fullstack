"""
security.py : 비밀번호 해시(hash) 도우미

왜 해시로 저장하나?
  DB 가 유출되어도 비밀번호 원문을 알 수 없게 하기 위해서다.
  해시는 "한 방향" 변환이라 해시값 → 원문으로 되돌릴 수 없다.
  로그인 확인은 "입력한 비밀번호를 같은 방법으로 해시해서 저장된 값과 같은지" 비교한다.

사용한 방법 : PBKDF2-HMAC-SHA256 (파이썬 내장 hashlib 에 들어 있는 표준 알고리즘)
  - salt(소금) : 유저마다 다른 무작위 값. 같은 비밀번호라도 해시가 달라져서
                 미리 계산해 둔 해시표(레인보우 테이블) 공격을 막는다.
  - iterations : 해시를 여러 번 반복해서 일부러 느리게 만든다 → 무차별 대입 공격이 어려워짐

저장 형식 :  "pbkdf2_sha256$반복횟수$salt(16진수)$해시(16진수)"
  → 나중에 검증할 때 필요한 정보(알고리즘·반복횟수·salt)를 한 문자열에 같이 넣어 둔다.

  ※ 실무에서는 bcrypt / argon2 같은 전용 라이브러리를 많이 쓴다.
    이 예제는 외부 라이브러리 없이 원리를 보기 위해 내장 모듈만 사용했다.

[사용 모듈] hashlib, hmac, secrets — 모두 파이썬 기본 내장 모듈 (설치 불필요)
  - hashlib : 해시 알고리즘 모음 (pbkdf2_hmac)
  - hmac    : compare_digest — 두 값을 "항상 같은 시간" 에 비교 (비교 시간으로 정답을 추측하는 공격 방지)
  - secrets : 암호학적으로 안전한 난수 (salt 생성용. random 모듈은 보안용으로 쓰면 안 된다)
"""

# ── 기본 내장 모듈 ──────────────────────────────
import hashlib
import hmac
import secrets

ALGORITHM = "pbkdf2_sha256"
ITERATIONS = 600_000  # 반복 횟수 (숫자 안의 _ 는 읽기 쉽게 끊어 쓴 것. 600000 과 같다)


def hash_password(password: str) -> str:
    """비밀번호 원문 → 저장용 해시 문자열."""
    salt = secrets.token_bytes(16)  # 16바이트 무작위 salt
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    # bytes.hex() : 바이트를 16진수 문자열로 바꿔서 VARCHAR 컬럼에 저장할 수 있게 한다
    return f"{ALGORITHM}${ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """입력한 비밀번호가 저장된 해시와 맞는지 확인한다."""
    try:
        algorithm, iterations, salt_hex, digest_hex = stored.split("$")
    except ValueError:  # 형식이 깨진 값이면 무조건 불일치
        return False
    if algorithm != ALGORITHM:
        return False
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations)
    )
    return hmac.compare_digest(digest.hex(), digest_hex)
