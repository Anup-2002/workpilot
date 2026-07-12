from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ToolResult:
    name: str
    output: str
    data: dict[str, Any] | None = None


class Tool(ABC):
    name: str
    description: str

    @abstractmethod
    async def run(self, user_id: str, arguments: dict[str, Any]) -> ToolResult:
        raise NotImplementedError

