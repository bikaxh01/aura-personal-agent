import ast
import operator
from typing import Any, Callable

from app.tools.base import BaseTool

Number = int | float

_BINARY_OPERATORS: dict[
    type[ast.operator], Callable[[Number, Number], Number]
] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPERATORS: dict[type[ast.unaryop], Callable[[Number], Number]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def _evaluate(node: ast.AST) -> Number:
    if isinstance(node, ast.Expression):
        return _evaluate(node.body)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(
            node.value, (int, float)
        ):
            raise ValueError("Only numeric constants are supported")
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPERATORS:
        left = _evaluate(node.left)
        right = _evaluate(node.right)
        return _BINARY_OPERATORS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPERATORS:
        return _UNARY_OPERATORS[type(node.op)](_evaluate(node.operand))
    raise ValueError("Unsupported expression")


class CalculatorTool(BaseTool):
    name: str = "calculate"
    description: str = "Evaluate a basic arithmetic expression."
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "expression": {
                "type": "string",
                "description": (
                    "Arithmetic expression using numbers and + - * / // % **, "
                    "for example '(2 + 3) * 4'."
                ),
            }
        },
        "required": ["expression"],
        "additionalProperties": False,
    }

    async def execute(
        self,
        expression: str,
        **kwargs: Any,
    ) -> dict[str, Any]:
        parsed = ast.parse(expression, mode="eval")
        return {
            "expression": expression,
            "result": _evaluate(parsed),
        }
