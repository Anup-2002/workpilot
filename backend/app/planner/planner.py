from dataclasses import dataclass


@dataclass(frozen=True)
class PlanStep:
    tool: str | None
    instruction: str


class Planner:
    def create_plan(self, message: str, selected_tools: list[str]) -> list[PlanStep]:
        if not selected_tools:
            return [PlanStep(tool=None, instruction="Respond to the user request")]
        return [PlanStep(tool=tool, instruction=f"Run {tool} for the request") for tool in selected_tools]

