import ast
import operator
from typing import Any

from app.tools.base import Tool, ToolResult


class CalculatorTool(Tool):
    name = "calculator"
    description = "Evaluate basic arithmetic expressions."
    _operators = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Pow: operator.pow,
        ast.USub: operator.neg,
    }

    async def run(self, user_id: str, arguments: dict[str, Any]) -> ToolResult:
        expression = str(arguments.get("expression", "0"))
        value = self._eval(ast.parse(expression, mode="eval").body)
        return ToolResult(self.name, f"{expression} = {value}", {"value": value})

    def _eval(self, node):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in self._operators:
            return self._operators[type(node.op)](self._eval(node.left), self._eval(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in self._operators:
            return self._operators[type(node.op)](self._eval(node.operand))
        raise ValueError("Unsupported expression")

