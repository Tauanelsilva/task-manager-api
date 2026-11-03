# API de tarefas

API REST para cadastrar uma pessoa, autenticar com JWT e gerenciar as tarefas dela. Cada lista enxerga só o que pertence àquele usuário.

## Stack

Python, FastAPI, SQLite e PyJWT. A senha fica como PBKDF2-HMAC-SHA256. A documentação interativa sobe em `/docs`.

## Rodar

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
$env:TASKS_JWT_SECRET = "um-segredo-local"
uvicorn app.main:app --reload
```

No Linux ou macOS, exporte `TASKS_JWT_SECRET` em vez de usar `$env:`. O valor padrão do código existe só para desenvolvimento.

Abra `http://127.0.0.1:8000/docs`.

## Testar

```bash
pytest
```

Os testes cobrem senha curta, e-mail repetido, login, filtro por status, tarefa de outra pessoa e token ausente ou inválido.

## Endpoints

| Método | Caminho | Uso |
| --- | --- | --- |
| POST | `/auth/register` | Cria a conta e devolve o token |
| POST | `/auth/login` | Entra com e-mail e senha |
| GET | `/tasks` | Lista as tarefas da pessoa. Aceita `?status=todo`, `doing` ou `done` |
| POST | `/tasks` | Cria uma tarefa |
| PATCH | `/tasks/{id}` | Altera título ou status |
| DELETE | `/tasks/{id}` | Remove a tarefa se ela for da pessoa autenticada |

## Docker

```bash
docker build -t tarefas .
docker run --rm -p 8000:8000 -e TASKS_JWT_SECRET=um-segredo-local tarefas
```

O banco SQLite vive dentro do container e some quando o container é removido.
