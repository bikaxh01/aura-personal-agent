# Aura Personal Agent API

FastAPI backend service for the Aura personal agent.

## Requirements

- Python 3.12+
- [uv](https://docs.astral.sh/uv/)

## Setup

```bash
uv sync
```

Create your local environment file from the example:

```powershell
Copy-Item .env.example .env
```

```bash
# macOS / Linux
cp .env.example .env
```

Update `.env` as needed. Real environment variables take precedence over `.env`.

## Run

```bash
uv run uvicorn app.main:app --reload
```

Or run using the host, port, and debug values from settings:

```bash
uv run python -m app.main
```

- API docs: http://localhost:8000/docs
- Health check: http://localhost:8000/health

## Test

```bash
uv run pytest
```

## Database

Models live in `app/models/` and inherit from `app/db/base.py`:

- `Conversation` (`conversations`): `id` UUID, `title`, timestamps
- `Message` (`messages`): `id` UUID, `conversation_id` FK, `role`, `content`, timestamps
- `MessageRole`: PostgreSQL enum `message_role` with values `user` and `assistant`

Async engine and session dependency are provided in `app/db/session.py` (`get_db`). PostgreSQL uses psycopg 3; SQLite (used by tests) uses `aiosqlite`.

Apply migrations:

```bash
uv run alembic upgrade head
uv run alembic downgrade -1
```

`migrations/env.py` reads `DATABASE_URL` from application settings, so the database URL does not need to be duplicated in `alembic.ini`.

## Configuration

Settings live in `app/core/config.py` and are loaded with `pydantic-settings`.

| Variable | Default | Description |
| --- | --- | --- |
| `APP_NAME` | `Aura Personal Agent API` | API title |
| `APP_VERSION` | `0.1.0` | API version |
| `ENVIRONMENT` | `development` | `development`, `testing`, `staging`, or `production` |
| `DEBUG` | `false` | Enable debug mode |
| `API_V1_PREFIX` | `/api/v1` | Prefix for versioned API routes |
| `HOST` | `0.0.0.0` | Server bind host |
| `PORT` | `8000` | Server port |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL` |
| `CORS_ORIGINS` | `http://localhost:3000,http://localhost:5173` | Comma-separated list or JSON array |
| `DATABASE_URL` | `sqlite+aiosqlite:///./aura.db` | SQLAlchemy async database URL (`DATABSE_URL` is accepted as a fallback) |
| `LLM_BASE_URL` | `https://api.tokenfactory.eu-south1.nebius.com/v1/` | OpenAI-compatible LLM endpoint |
| `LLM_API_KEY` | unset | LLM API key (stored as `SecretStr`) |

Use `get_settings()` from `app.core.config` to access validated settings. It is cached, so import it from there rather than instantiating `Settings` in application code.

Create an OpenAI-compatible client using `LLM_API_KEY` and `LLM_BASE_URL`:

```python
from app.core.llm import create_llm_client

client = create_llm_client()
```

## Project Structure

```text
app/
  api/routes/      # FastAPI route modules
  core/config.py   # Pydantic settings
  core/llm.py      # OpenAI-compatible LLM client factory
  db/base.py       # Declarative base, naming conventions, mixins
  db/session.py    # Async engine, session factory, get_db dependency
  models/          # SQLAlchemy models (Conversation, Message)
  schemas/         # Pydantic request/response models
  main.py          # App factory and ASGI entrypoint
migrations/        # Alembic migrations
tests/             # Pytest suite
alembic.ini        # Alembic configuration
.env.example       # Environment variable template
```

## Dependencies

- **Runtime:** FastAPI, Uvicorn, Pydantic, pydantic-settings, SQLAlchemy (async), Alembic, psycopg 3, aiosqlite, OpenAI SDK
- **Development:** pytest, pytest-asyncio, httpx
