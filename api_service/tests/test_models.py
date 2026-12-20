import uuid
from collections.abc import AsyncGenerator

import pytest_asyncio
from sqlalchemy import event, select, text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import selectinload

from app.db.base import Base
from app.models import Conversation, Message, MessageRole


@pytest_asyncio.fixture
async def db_session(tmp_path) -> AsyncGenerator[AsyncSession, None]:
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp_path / 'test.db'}",
    )

    @event.listens_for(engine.sync_engine, "connect")
    def enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    async with session_factory() as session:
        yield session

    await engine.dispose()


async def test_creates_conversation_and_messages(
    db_session: AsyncSession,
) -> None:
    conversation = Conversation(title="Trip planning")
    conversation.messages.extend(
        [
            Message(
                role=MessageRole.USER,
                content="Plan a weekend in Lisbon",
            ),
            Message(
                role=MessageRole.ASSISTANT,
                content="Here is a two-day itinerary.",
            ),
        ]
    )

    db_session.add(conversation)
    await db_session.commit()

    result = await db_session.execute(
        select(Conversation)
        .where(Conversation.id == conversation.id)
        .options(selectinload(Conversation.messages))
    )
    saved = result.scalar_one()

    assert isinstance(saved.id, uuid.UUID)
    assert saved.title == "Trip planning"
    assert saved.created_at is not None
    assert saved.updated_at is not None
    assert len(saved.messages) == 2

    user_message, assistant_message = saved.messages
    assert user_message.id != assistant_message.id
    assert user_message.conversation_id == saved.id
    assert user_message.role is MessageRole.USER
    assert user_message.content == "Plan a weekend in Lisbon"
    assert assistant_message.role is MessageRole.ASSISTANT
    assert assistant_message.content == "Here is a two-day itinerary."

    raw_roles = await db_session.execute(
        text("SELECT role FROM messages ORDER BY created_at")
    )
    assert set(raw_roles.scalars().all()) == {"user", "assistant"}

    columns = await db_session.execute(text("PRAGMA table_info(conversations)"))
    assert "metadata" not in {row.name for row in columns}


async def test_tool_message_roles_persist(db_session: AsyncSession) -> None:
    conversation = Conversation(title="Weather")
    conversation.messages.extend(
        [
            Message(
                role=MessageRole.TOOL_REQUEST,
                content='{"city": "Lisbon"}',
            ),
            Message(
                role=MessageRole.TOOL_RESPONSE,
                content='{"temperature_c": 22}',
            ),
        ]
    )
    db_session.add(conversation)
    await db_session.commit()

    result = await db_session.execute(
        select(Message).order_by(Message.role)
    )
    saved = list(result.scalars().all())
    assert {message.role for message in saved} == {
        MessageRole.TOOL_REQUEST,
        MessageRole.TOOL_RESPONSE,
    }

    raw_roles = await db_session.execute(text("SELECT role FROM messages"))
    assert set(raw_roles.scalars().all()) == {
        "tool_request",
        "tool_response",
    }


async def test_deleting_conversation_deletes_its_messages(
    db_session: AsyncSession,
) -> None:
    conversation = Conversation(title="Temporary")
    conversation.messages.append(
        Message(role=MessageRole.USER, content="Delete me")
    )
    db_session.add(conversation)
    await db_session.commit()

    await db_session.delete(conversation)
    await db_session.commit()

    remaining = await db_session.scalar(select(Message))
    assert remaining is None
