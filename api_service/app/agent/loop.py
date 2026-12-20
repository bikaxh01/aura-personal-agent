import json
import logging
from typing import Any

from openai.types.chat import ChatCompletionMessageParam

from app.core.llm import LLMClient
from app.schemas.llm import LLMOutput, LLMOutputType, ToolCall
from app.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)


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
        logger.info(
            "Starting agent loop messages=%d tools=%d max_iterations=%d",
            len(conversation),
            len(tools),
            self.MAX_ITERATIONS,
        )

        for iteration in range(1, self.MAX_ITERATIONS + 1):
            logger.info(
                "Agent iteration %d/%d: calling LLM with %d messages",
                iteration,
                self.MAX_ITERATIONS,
                len(conversation),
            )
            output = await self.llm_client.send(
                list(conversation),
                tools=tools,
            )
            logger.info(
                "LLM response iteration=%d type=%s content_length=%d "
                "tool_calls=%d",
                iteration,
                output.type.value,
                len(output.content or ""),
                len(output.tool_calls),
            )

            if output.type == LLMOutputType.ERROR:
                logger.error(
                    "Agent loop failed iteration=%d error=%s",
                    iteration,
                    output.error,
                )
                return output

            if output.type != LLMOutputType.TOOL_CALL:
                logger.info(
                    "Agent loop completed iteration=%d type=%s",
                    iteration,
                    output.type.value,
                )
                return output

            if not output.tool_calls:
                logger.error(
                    "Tool call response missing tool_calls iteration=%d",
                    iteration,
                )
                return LLMOutput(
                    type=LLMOutputType.ERROR,
                    error="Tool call response did not include tool calls",
                )

            logger.info(
                "Processing %d tool call(s) iteration=%d",
                len(output.tool_calls),
                iteration,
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
                logger.info(
                    "Executing tool iteration=%d tool=%s tool_call_id=%s",
                    iteration,
                    tool_call.name,
                    tool_call.id,
                )
                logger.debug(
                    "Tool arguments tool=%s arguments=%r",
                    tool_call.name,
                    tool_call.arguments,
                )
                tool_result = await self._execute_tool(tool_call)
                logger.info(
                    "Tool finished tool=%s tool_call_id=%s result_length=%d",
                    tool_call.name,
                    tool_call.id,
                    len(tool_result),
                )
                logger.debug(
                    "Tool result tool=%s result=%s",
                    tool_call.name,
                    tool_result,
                )
                conversation.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": tool_result,
                    }
                )

        logger.error(
            "Agent loop reached maximum iterations=%d",
            self.MAX_ITERATIONS,
        )
        return LLMOutput(
            type=LLMOutputType.ERROR,
            error="Maximum iterations reached",
        )

    async def _execute_tool(self, tool_call: ToolCall) -> str:
        tool = self.registry.get(tool_call.name)
        if tool is None:
            logger.warning(
                "Tool not found tool=%s tool_call_id=%s",
                tool_call.name,
                tool_call.id,
            )
            return json.dumps({"error": f"Tool '{tool_call.name}' not found"})

        try:
            result = await tool.execute(**tool_call.arguments)
        except Exception as exc:
            logger.exception(
                "Tool execution failed tool=%s tool_call_id=%s",
                tool_call.name,
                tool_call.id,
            )
            return json.dumps(
                {"error": f"Tool '{tool_call.name}' failed: {exc}"}
            )

        if isinstance(result, str):
            return result
        return json.dumps(result, default=str)
