"""API de tarefas com dono, status e token."""

from contextlib import asynccontextmanager

import jwt
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, field_validator

from app.database import init_db, now, session
from app.security import create_token, hash_password, read_token, verify_password

bearer = HTTPBearer(auto_error=False)


class Credentials(BaseModel):
    email: str
    password: str = Field(min_length=8)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        email = value.strip().lower()
        if "@" not in email or email.startswith("@") or email.endswith("@"):
            raise ValueError("informe um e-mail válido")
        return email


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=140)
    status: str = "todo"

    @field_validator("status")
    @classmethod
    def known_status(cls, value: str) -> str:
        if value not in {"todo", "doing", "done"}:
            raise ValueError("status deve ser todo, doing ou done")
        return value


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=140)
    status: str | None = None

    @field_validator("status")
    @classmethod
    def known_status(cls, value: str | None) -> str | None:
        if value is not None and value not in {"todo", "doing", "done"}:
            raise ValueError("status deve ser todo, doing ou done")
        return value


def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI):
        init_db()
        yield

    app = FastAPI(
        title="Tarefas",
        description="API de tarefas por usuário, com cadastro e JWT.",
        version="1.0.0",
        lifespan=lifespan,
    )

    def current_user(
        credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    ) -> int:
        if credentials is None:
            raise HTTPException(status_code=401, detail="token ausente")
        try:
            payload = read_token(credentials.credentials)
        except jwt.PyJWTError as error:
            raise HTTPException(status_code=401, detail="token inválido") from error
        return int(payload["sub"])

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.post("/auth/register", status_code=201)
    def register(body: Credentials) -> dict:
        with session() as connection:
            exists = connection.execute(
                "SELECT id FROM users WHERE email = ?", (body.email,)
            ).fetchone()
            if exists:
                raise HTTPException(status_code=409, detail="e-mail já cadastrado")
            cursor = connection.execute(
                "INSERT INTO users (email, password_hash, created_at) VALUES (?, ?, ?)",
                (body.email, hash_password(body.password), now()),
            )
            user_id = int(cursor.lastrowid)
        return {"token": create_token(user_id, body.email)}

    @app.post("/auth/login")
    def login(body: Credentials) -> dict:
        with session() as connection:
            row = connection.execute(
                "SELECT id, password_hash FROM users WHERE email = ?", (body.email,)
            ).fetchone()
        if row is None or not verify_password(body.password, row["password_hash"]):
            raise HTTPException(status_code=401, detail="credenciais inválidas")
        return {"token": create_token(int(row["id"]), body.email)}

    @app.get("/tasks")
    def list_tasks(status: str | None = None, user_id: int = Depends(current_user)) -> list:
        query = "SELECT id, title, status, created_at FROM tasks WHERE user_id = ?"
        params: list = [user_id]
        if status is not None:
            if status not in {"todo", "doing", "done"}:
                raise HTTPException(status_code=422, detail="status desconhecido")
            query += " AND status = ?"
            params.append(status)
        query += " ORDER BY id"
        with session() as connection:
            rows = connection.execute(query, params).fetchall()
        return [dict(row) for row in rows]

    @app.post("/tasks", status_code=201)
    def create_task(body: TaskIn, user_id: int = Depends(current_user)) -> dict:
        with session() as connection:
            cursor = connection.execute(
                """
                INSERT INTO tasks (user_id, title, status, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (user_id, body.title.strip(), body.status, now()),
            )
            task_id = int(cursor.lastrowid)
        return {"id": task_id, "title": body.title.strip(), "status": body.status}

    @app.patch("/tasks/{task_id}")
    def update_task(
        task_id: int, body: TaskUpdate, user_id: int = Depends(current_user)
    ) -> dict:
        with session() as connection:
            row = connection.execute(
                "SELECT id, title, status FROM tasks WHERE id = ? AND user_id = ?",
                (task_id, user_id),
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="tarefa não encontrada")
            title = body.title.strip() if body.title else row["title"]
            status = body.status or row["status"]
            connection.execute(
                "UPDATE tasks SET title = ?, status = ? WHERE id = ?",
                (title, status, task_id),
            )
        return {"id": task_id, "title": title, "status": status}

    @app.delete("/tasks/{task_id}", status_code=204)
    def delete_task(task_id: int, user_id: int = Depends(current_user)) -> None:
        with session() as connection:
            cursor = connection.execute(
                "DELETE FROM tasks WHERE id = ? AND user_id = ?", (task_id, user_id)
            )
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="tarefa não encontrada")

    return app


app = create_app()
