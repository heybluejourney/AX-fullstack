from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI()

class Todo(BaseModel):                #BaseModel 상속
    title : str
    done: bool = False

todos: dict[int, Todo] = {}   # key, Value

@app.get("/todos")
def list_todos():
    return todos

@app.post("/todos")
def create_todo(todo: Todo):
    new_id = max(todos, default=0) + 1
    todos[new_id] = todo
    return {"id": new_id, "title":todo.title, "done": todo.done}


@app.delete("/todos/{id}")
def delete_todo(id: int):            # 삭제는 id만 있으면 되므로 body(Todo)가 필요 없음
    if id not in todos:
        raise HTTPException(404, "없는 ID")
    todo = todos.pop(id)               # dict에서 꺼내면서 삭제
    return {"id" : id, **todo.model_dump()}



''' 
@app.delete("/todos/{id}")
def delete_todo(id: int, todo: Todo):
    if id not in todos:
        raise HTTPException(404, "없는 ID")
    todos[id] = todo
    return {"id": id, **todo.model_dump()}
    '''