from openai import AsyncOpenAI
from openai.types.chat import ChatCompletionMessageParam

from app.core.config import Settings, get_settings
from app.schemas.llm import LLMOutput, LLMOutputType


class LLMClient:
    """Async OpenAI-compatible chat client."""

    MODEL = "deepseek-ai/DeepSeek-V4.1-Flash-1017"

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
    ) -> LLMOutput:
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
            )
            content = response.choices[0].message.content
        except Exception as exc:
            return LLMOutput(
                type=LLMOutputType.ERROR,
                error=str(exc),
            )

        if not content:
            return LLMOutput(
                type=LLMOutputType.ERROR,
                error="LLM returned an empty response",
            )

        return LLMOutput(
            type=LLMOutputType.MESSAGE,
            content=content,
        )

    async def close(self) -> None:
        await self.client.close()
