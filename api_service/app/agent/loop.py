import json
from typing import Any

from openai.types.chat import ChatCompletionMessageParam

from app.core.llm import LLMClient
from app.schemas.llm import LLMOutput, LLMOutputType, ToolCall
from app.tools.registry import ToolRegistry


class AgentLoop:
    """Runs the LLM/tool-call loop until a final response is produced."""

    MAX_ITERATIONS = 5

    def __init__(
        self,
        registry: ToolRegistry,
        llm_client: LLMClient,
    ) -> None:
        self.registry = registry
        self.llm_client = llm_client

    async def run(
        self,
        messages: list[ChatCompletionMessageParam],
    ) -> LLMOutput:
        conversation: list[Any] = list(messages)
        tools = self.registry.definitions()

        for _ in range(self.MAX_ITERATIONS):
            output = await self.llm_client.send(
                list(conversation),
                tools=tools,
            )

            if output.type != LLMOutputType.TOOL_CALL:
                return output

            if not output.tool_calls:
                return LLMOutput(
                    type=LLMOutputType.ERROR,
                    error="Tool call response did not include tool calls",
                )

            conversation.append(
                {
                    "role": "assistant",
                    "content": output.content,
                    "tool_calls": [
                        {
                            "id": tool_call.id,
                            "type": "function",
                            "function": {
                                "name": tool_call.name,
                                "arguments": json.dumps(tool_call.arguments),
                            },
                        }
                        for tool_call in output.tool_calls
                    ],
                }
            )

            for tool_call in output.tool_calls:
                tool_result = await self._execute_tool(tool_call)
                conversation.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": tool_result,
                    }
                )

        return LLMOutput(
            type=LLMOutputType.ERROR,
            error="Maximum iterations reached",
        )

    async def _execute_tool(self, tool_call: ToolCall) -> str:
        tool = self.registry.get(tool_call.name)
        if tool is None:
            return json.dumps(
                {"error": f"Tool '{tool_call.name}' not found"}
            )

        try:
            result = await tool.execute(**tool_call.arguments)
        except Exception as exc:
            return json.dumps(
                {"error": f"Tool '{tool_call.name}' failed: {exc}"}
            )

        if isinstance(result, str):
            return result
        return json.dumps(result, default=str)
