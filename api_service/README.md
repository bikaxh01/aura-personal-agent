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
- Create conversation: `POST http://localhost:8000/api/v1/conversations`

```json
{
  "title": "Trip planning"
}
```

Returns `201 Created` with the conversation (`id`, `title`, `created_at`, `updated_at`). `title` is optional and limited to 255 characters.

- Create user message: `POST http://localhost:8000/api/v1/conversations/{conversation_id}/messages`

```json
{
  "content": "Plan a weekend in Lisbon"
}
```

Creates a `user` message through `ConversationContext`, loads stored conversation messages (including `tool_request` and `tool_response` rows) into OpenAI format, runs `AgentLoop` with the registered tool definitions, persists each tool request/result and the final assistant reply through `ConversationContext`, and returns that assistant message with `201 Created` (`id`, `conversation_id`, `role`, `content`, `created_at`, `updated_at`).

Returns `404` if the conversation does not exist, `422` for blank content, and `502` if the LLM fails. The user message remains saved if the LLM call fails.

On startup, the app connects to the database and runs `SELECT 1`; startup fails if the database is unreachable. The engine is disposed on shutdown.

On Windows, async psycopg requires a selector event loop. `uv run python -m app.main` and `uv run uvicorn app.main:app --reload` handle this. For Uvicorn without reload on Windows, pass:

```bash
uv run uvicorn app.main:app --loop app.core.loop:selector_event_loop_factory
```

## Test

```bash
uv run pytest
```

## Database

Models live in `app/models/` and inherit from `app/db/base.py`:

- `Conversation` (`conversations`): `id` UUID, `title`, timestamps
- `Message` (`messages`): `id` UUID, `conversation_id` FK, `role`, `content`, timestamps
- `MessageRole`: PostgreSQL enum `message_role` with values `user`, `assistant`, `tool_request`, and `tool_response`

Async engine and session dependency are provided in `app/db/session.py` (`get_db`). PostgreSQL uses psycopg 3; SQLite (used by tests) uses `aiosqlite`.

Apply migrations:

```bash
uv run alembic upgrade head
uv run alembic downgrade -1
```

`migrations/env.py` reads `DATABASE_URL` from application settings, so the database URL does not need to be duplicated in `alembic.ini`.

## Architecture

Requests flow through three layers:

```text
Controller (app/api/routes)
  -> Service (app/services)
    -> Repository (app/repositories)
      -> SQLAlchemy AsyncSession
```

- **Controllers** validate HTTP input, call the service, and return the response.
- **Services** hold business logic and call repository methods. They never use the DB session directly.
- **Repositories** perform all database operations (add, commit, rollback, refresh, queries).
- `app/api/dependencies.py` wires the session into a repository and the repository into a service via FastAPI `Depends`.

## Agent Loop

`ConversationContext` owns the agent message list and persists `user`, `assistant`, `tool_request`, and `tool_response` messages through `MessageRepository`. Tool requests/results are stored as JSON payloads so they can be reconstructed into OpenAI `tool_calls` and `role="tool"` messages when loading conversation history.

`AgentLoop.run(messages_or_context)` takes an existing `ConversationContext` (or wraps a message list) and orchestrates tool use:

1. Sends the conversation plus `registry.definitions()` to `LLMClient.send()`.
2. If the LLM returns `type="tool_call"` with `tool_calls`, appends an assistant message containing those tool calls, executes each tool via the registry, and appends one `role="tool"` message per tool call (`tool_call_id` + result content).
3. Calls the LLM again with the updated conversation.
4. Returns the first non-tool-call output, or `LLMOutput(type="error", error="Maximum iterations reached")` after `MAX_ITERATIONS = 5`.

Tool results are JSON-encoded; unknown or failing tools produce an error payload as the tool message so the LLM can recover.

## Built-in Tools

All tools extend `BaseTool` and are registered by `create_tool_registry()`:

| Tool name | Class | Behavior |
| --- | --- | --- |
| `get_weather` | `WeatherTool` | Mocked weather for a city |
| `calculate` | `CalculatorTool` | Safe arithmetic expression evaluation |
| `get_current_time` | `CurrentTimeTool` | Current UTC date/time |
| `web_search` | `SearchTool` | Mocked search results for a query |
| `create_reminder` | `ReminderTool` | Mocked reminder creation |
| `save_note` | `SaveNoteTool` | Mocked note saving |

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
| `LOG_DIR` | `<project>/logs` | Directory for date-based log files |
| `CORS_ORIGINS` | `http://localhost:3000,http://localhost:5173` | Comma-separated list or JSON array |
| `DATABASE_URL` | `sqlite+aiosqlite:///./aura.db` | SQLAlchemy async database URL (`DATABSE_URL` is accepted as a fallback) |
| `LLM_BASE_URL` | `https://api.tokenfactory.eu-south1.nebius.com/v1/` | OpenAI-compatible LLM endpoint |
| `LLM_API_KEY` | unset | LLM API key (stored as `SecretStr`) |

Use `get_settings()` from `app.core.config` to access validated settings. It is cached, so import it from there rather than instantiating `Settings` in application code.

Logging is configured with [Loguru](https://github.com/Delgan/loguru) in `app.core.logging`. Logs are written to stderr and to a daily file `aura_YYYY-MM-DD.log` inside `LOG_DIR`; files rotate at midnight and are retained for 30 days. `MessageService`, `AgentLoop`, and `LLMClient` log each step (message save/history load, agent iterations, tool execution, LLM attempts/retries, and errors). At `DEBUG`, message content, tool arguments, and tool results are also logged; `INFO` logs counts, IDs, roles, and outcomes.

`LLMClient.send()` retries failed or empty responses up to 3 times after the initial attempt, using exponential backoff delays of 1s, 2s, and 4s. If all attempts fail, it returns `LLMOutput(type="error", error=...)`.

Use `LLMClient` to call the OpenAI-compatible chat completions endpoint configured with `LLM_API_KEY` and `LLM_BASE_URL`:

```python
from app.core.llm import LLMClient

llm = LLMClient()
output = await llm.send(
    [
        {"role": "user", "content": "Hello"},
    ],
    tools=tool_registry.definitions(),
)
```

If a non-empty `tools` list is passed, the client sends `tools=...` and `tool_choice="auto"` to the chat completions API. If `tools` is omitted or empty, neither parameter is sent.

## Project Structure

```text
app/
  agent/context.py               # ConversationContext message history helper
  agent/loop.py                  # AgentLoop (LLM + tool execution loop)
  api/dependencies.py            # Wires DB -> repository -> service
  api/routes/                    # Controllers (health, conversations)
  core/config.py                 # Pydantic settings
  core/llm.py                    # LLMClient and chat completion call + retry logs
  core/logging.py                # Loguru configuration from LOG_LEVEL
  core/loop.py                   # Windows selector event-loop factory
  db/base.py                     # Declarative base with UUID id and timestamps
  db/session.py                  # Async engine, session factory, get_db dependency
  models/                        # SQLAlchemy models (Conversation, Message)
  repositories/                  # Database operations only
  services/                      # Business logic; calls repositories
  tools/                         # BaseTool, ToolRegistry, and tool implementations
  schemas/                       # Pydantic request/response models
  main.py                        # App factory, lifespan, and ASGI entrypoint
migrations/        # Alembic migrations
tests/             # Pytest suite
alembic.ini        # Alembic configuration
.env.example       # Environment variable template
```

## Dependencies

- **Runtime:** FastAPI, Uvicorn, Pydantic, pydantic-settings, SQLAlchemy (async), Alembic, psycopg 3, aiosqlite, OpenAI SDK
- **Development:** pytest, pytest-asyncio, httpx
