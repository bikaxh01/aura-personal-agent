import json
from typing import Any

from loguru import logger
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
        logger.info(
            "Starting agent loop messages={} tools={} max_iterations={}",
            len(conversation),
            len(tools),
            self.MAX_ITERATIONS,
        )

        for iteration in range(1, self.MAX_ITERATIONS + 1):
            logger.info(
                "Agent iteration {}/{}: calling LLM with {} messages",
                iteration,
                self.MAX_ITERATIONS,
                len(conversation),
            )
            output = await self.llm_client.send(
                list(conversation),
                tools=tools,
            )
            logger.info(
                "LLM response iteration={} type={} content_length={} "
                "tool_calls={}",
                iteration,
                output.type.value,
                len(output.content or ""),
                len(output.tool_calls),
            )

            if output.type == LLMOutputType.ERROR:
                logger.error(
                    "Agent loop failed iteration={} error={}",
                    iteration,
                    output.error,
                )
                return output

            if output.type != LLMOutputType.TOOL_CALL:
                logger.info(
                    "Agent loop completed iteration={} type={}",
                    iteration,
                    output.type.value,
                )
                return output

            if not output.tool_calls:
                logger.error(
                    "Tool call response missing tool_calls iteration={}",
                    iteration,
                )
                return LLMOutput(
                    type=LLMOutputType.ERROR,
                    error="Tool call response did not include tool calls",
                )

            logger.info(
                "Processing {} tool call(s) iteration={}",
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
                    "Executing tool iteration={} tool={} tool_call_id={}",
                    iteration,
                    tool_call.name,
                    tool_call.id,
                )
                logger.debug(
                    "Tool arguments tool={} arguments={!r}",
                    tool_call.name,
                    tool_call.arguments,
                )
                tool_result = await self._execute_tool(tool_call)
                logger.info(
                    "Tool finished tool={} tool_call_id={} result_length={}",
                    tool_call.name,
                    tool_call.id,
                    len(tool_result),
                )
                logger.debug(
                    "Tool result tool={} result={}",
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
            "Agent loop reached maximum iterations={}",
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
                "Tool not found tool={} tool_call_id={}",
                tool_call.name,
                tool_call.id,
            )
            return json.dumps({"error": f"Tool '{tool_call.name}' not found"})

        try:
            result = await tool.execute(**tool_call.arguments)
        except Exception as exc:
            logger.exception(
                "Tool execution failed tool={} tool_call_id={}",
                tool_call.name,
                tool_call.id,
            )
            return json.dumps(
                {"error": f"Tool '{tool_call.name}' failed: {exc}"}
            )

        if isinstance(result, str):
            return result
        return json.dumps(result, default=str)
