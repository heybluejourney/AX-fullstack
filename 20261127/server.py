from fastapi import FastAPI

app = FastAPI()

@app.get("/hello")   # @ decorator 함수를 꾸며줌
def hello():
    return {"message" : "hello world!"}


@app.get("/hello/{name}")   # {name} 자리에 들어온 값이 함수의 name 인자로 전달됨
def hello_name(name: str):
    return {"message": f"hello {name}!"}


@app.get("/add")
def add(a: int, b: int):  # 응답셋트를 쿼리파라미터
    return {"result": a + b}

# http://127.0.0.1:8000/add?a=1&b=2  -> ?뒤에 쿼리파라미터
# @app.get() decorating으로 부르는 routing 경로(주소)