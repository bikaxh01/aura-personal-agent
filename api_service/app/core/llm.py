import asyncio
import json
from typing import Any

from loguru import logger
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
        logger.debug(
            "Initialized LLM client model={} base_url={}",
            self.model,
            app_settings.llm_base_url,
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

        total_attempts = self.MAX_RETRIES + 1
        for attempt in range(total_attempts):
            logger.info(
                "Sending LLM request model={} messages={} tools={} "
                "attempt={}/{}",
                self.model,
                len(messages),
                len(tools or []),
                attempt + 1,
                total_attempts,
            )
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
                logger.warning(
                    "LLM request attempt {}/{} failed error={}",
                    attempt + 1,
                    total_attempts,
                    last_error,
                )
            else:
                if tool_calls:
                    logger.info(
                        "LLM returned tool call tool_calls={} content_length={}",
                        len(tool_calls),
                        len(content or ""),
                    )
                    return LLMOutput(
                        type=LLMOutputType.TOOL_CALL,
                        content=content,
                        tool_calls=tool_calls,
                    )
                if content:
                    logger.info(
                        "LLM returned message content_length={}",
                        len(content),
                    )
                    return LLMOutput(
                        type=LLMOutputType.MESSAGE,
                        content=content,
                    )
                last_error = "LLM returned an empty response"
                logger.warning(
                    "LLM returned empty response attempt={}/{}",
                    attempt + 1,
                    total_attempts,
                )

            if attempt < self.MAX_RETRIES:
                delay = self.RETRY_BASE_DELAY_SECONDS * (2**attempt)
                logger.info(
                    "Retrying LLM request delay_seconds={:.1f} next_attempt={}/{}",
                    delay,
                    attempt + 2,
                    total_attempts,
                )
                await asyncio.sleep(delay)

        logger.error(
            "LLM request failed after {} attempts error={}",
            total_attempts,
            last_error,
        )
        return LLMOutput(
            type=LLMOutputType.ERROR,
            error=last_error,
        )

    async def close(self) -> None:
        await self.client.close()
