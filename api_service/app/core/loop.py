import asyncio


def selector_event_loop_factory() -> asyncio.AbstractEventLoop:
    """Create a selector event loop (required by psycopg async on Windows)."""
    return asyncio.SelectorEventLoop()
