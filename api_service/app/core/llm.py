import asyncio
from typing import Any

from openai import AsyncOpenAI
from openai.types.chat import ChatCompletionMessageParam

from app.core.config import Settings, get_settings
from app.schemas.llm import LLMOutput, LLMOutputType


class LLMClient:
    """Async OpenAI-compatible chat client."""

    MODEL = "zai-org/GLM-5.4"
    MAX_RETRIES = 3
    RETRY_BASE_DELAY_SECONDS = 1.0

    def __init__(self, settings: Settings | None = None) -> None:
        app_settings = settings or get_settings()
        if app_settings.llm_api_key is None:
            raise ValueError("LLM_API_KEY is not configured")

        self.model = self.MODEL
        self.client = AsyncOpenAI(
            api_key=app_settings.llm_api_key.get_secret_value(),
            base_url=app_settings.llm_base_url,
        )

    async def send(
        self,
        messages: list[ChatCompletionMessageParam],
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMOutput:
        last_error = "LLM request failed"

        request: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
        }
        if tools:
            request["tools"] = tools
            request["tool_choice"] = "auto"

        for attempt in range(self.MAX_RETRIES + 1):
            try:
                response = await self.client.chat.completions.create(**request)
                content = response.choices[0].message.content
            except Exception as exc:
                last_error = str(exc)
            else:
                if content:
                    return LLMOutput(
                        type=LLMOutputType.MESSAGE,
                        content=content,
                    )
                last_error = "LLM returned an empty response"

            if attempt < self.MAX_RETRIES:
                delay = self.RETRY_BASE_DELAY_SECONDS * (2**attempt)
                await asyncio.sleep(delay)

        return LLMOutput(
            type=LLMOutputType.ERROR,
            error=last_error,
        )

    async def close(self) -> None:
        await self.client.close()
