from app.vectorstore.base import RetrievedChunk


class PromptBuilder:
    def build(
        self,
        message: str,
        recent_messages: list[dict[str, str]],
        memory: list[dict[str, str]],
        chunks: list[RetrievedChunk],
        tool_outputs: list[str],
    ) -> str:
        context = "\n".join(f"{item['role']}: {item['content']}" for item in recent_messages[-8:])
        short_memory = "\n".join(f"{item['role']}: {item['content']}" for item in memory[-8:])
        citations = "\n".join(f"Citation: {chunk.citation}\n{chunk.text}" for chunk in chunks)
        tools = "\n".join(tool_outputs)
        return (
            "You are WorkPilot, a concise office productivity assistant.\n"
            "Grounding rules:\n"
            "- Do not invent facts, dates, names, inbox content, calendar events, or document details.\n"
            "- Use retrieved document context only when it is provided below.\n"
            "- If evidence is missing, say what is missing and what route/tool should be checked.\n"
            "- Treat tool results as completed actions only when they explicitly say completed/sent/saved/created.\n"
            "- Include citations only from the provided Citation labels.\n\n"
            f"Recent conversation:\n{context}\n\n"
            f"Short-term memory:\n{short_memory}\n\n"
            f"Retrieved document context:\n{citations}\n\n"
            f"Tool results:\n{tools}\n\n"
            f"User request: {message}\n"
            "Return: answer, completed actions, missing information, and next step when useful."
        )
