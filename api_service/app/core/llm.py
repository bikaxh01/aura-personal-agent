import asyncio
import json
from typing import Any

from openai import AsyncOpenAI
from openai.types.chat import ChatCompletionMessageParam

from app.core.config import Settings, get_settings
from app.schemas.llm import LLMOutput, LLMOutputType, ToolCall


def _parse_tool_calls(raw_tool_calls: list[Any]) -> list[ToolCall]:
    tool_calls: list[ToolCall] = []
    for raw_tool_call in raw_tool_calls:
        raw_arguments = raw_tool_call.function.arguments
        if isinstance(raw_arguments, str):
            arguments = json.loads(raw_arguments or "{}")
        else:
            arguments = raw_arguments
        if not isinstance(arguments, dict):
            raise ValueError("Tool call arguments must be a JSON object")

        tool_calls.append(
            ToolCall(
                id=raw_tool_call.id,
                name=raw_tool_call.function.name,
                arguments=arguments,
            )
        )
    return tool_calls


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
                message = response.choices[0].message
                content = message.content
                raw_tool_calls = getattr(message, "tool_calls", None)
                tool_calls = (
                    _parse_tool_calls(raw_tool_calls) if raw_tool_calls else []
                )
            except Exception as exc:
                last_error = str(exc)
            else:
                if tool_calls:
                    return LLMOutput(
                        type=LLMOutputType.TOOL_CALL,
                        content=content,
                        tool_calls=tool_calls,
                    )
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
