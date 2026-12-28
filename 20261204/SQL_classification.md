DDL -> 정의어 (CREATE, DROP, ALTER, TUNCATE ..)

DML -> 조작어 (INSERT, DELETE, UPDATE ..)

DQL -> 질의어 (SELECT, WHERE)

DCL -> 제어어 (REVIKE, GRANT)

TCL -> 트랜젝션 제어어 (COMMIT, ROLLBACK, SAVEPOINT)

mydb 백업 -> mydb.dump

pg psql -U postgres -c "CREATE DATABASE community" -> 새로운 데이터베이스 만들고
pg pg_restore -U postgres -d community /tmp/mydb.dump

검증 후 -> 실제 앱에 전환

검증단계에서 데이터 작업한 실수가 적을 때 - 여기서는 댓글 50개 지운것뿐
