import structlog
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.prebuilt import create_react_agent

from app.agents.state import AgentState
from app.memory.redis_memory import ShortTermMemory
from app.rag.retriever import Retriever
from app.repositories.conversation_repository import ConversationRepository
from app.tools.registry import ToolRegistry

logger = structlog.get_logger()


class AssistantGraph:
    def __init__(
        self,
        conversations: ConversationRepository,
        memory: ShortTermMemory,
        retriever: Retriever,
        tools: ToolRegistry,
        llm,  # BaseChatModel from get_chat_model()
    ):
        self.conversations = conversations
        self.memory = memory
        self.retriever = retriever
        self.tools = tools
        self.llm = llm

        # Convert workspace tools to LangChain StructuredTools
        self.lc_tools = self.tools.get_langchain_tools()
        
        # Create the dynamic ReAct agent
        self.agent = create_react_agent(self.llm, tools=self.lc_tools)

    async def run(self, state: dict) -> dict:
        """
        Executes the ReAct loop.
        state expects: user_id, conversation_id, document_id, message
        """
        user_id = state["user_id"]
        conversation_id = state["conversation_id"]
        document_id = state.get("document_id")
        user_message = state["message"]

        # 1. Load Context & Memory
        try:
            recent_db_msgs = await self.conversations.recent_messages(conversation_id)
            recent_history = "\n".join(f"{m.role}: {m.content}" for m in recent_db_msgs)
        except Exception as e:
            logger.warning("context.load.failed", error=str(e))
            recent_history = ""

        try:
            short_term = await self.memory.recent(conversation_id)
            memory_context = "\n".join(f"{m['role']}: {m['content']}" for m in short_term)
        except Exception as e:
            logger.warning("memory.load.failed", error=str(e))
            memory_context = ""

        # 2. Retrieve Document Context (RAG) if applicable
        rag_context = ""
        try:
            chunks = await self.retriever.retrieve(user_id, user_message, document_id)
            if chunks:
                rag_context = "\n\n".join(f"[{c.citation}] {c.text}" for c in chunks)
        except Exception as e:
            logger.warning("rag.load.failed", error=str(e))

        # 3. Construct the System Prompt
        system_prompt = (
            "You are WorkPilot, a highly capable AI assistant acting as a unified layer across an Office Productivity Suite.\n"
            "You have access to a suite of tools. Use them to help the user achieve their goals. You can sequence tools together (e.g. search for a location, then schedule a meeting). "
            "Always think step by step. If a tool fails, tell the user gracefully.\n\n"
        )
        if recent_history:
            system_prompt += f"--- Recent Conversation ---\n{recent_history}\n\n"
        if memory_context:
            system_prompt += f"--- Short Term Memory ---\n{memory_context}\n\n"
        if rag_context:
            system_prompt += f"--- Retrieved Knowledge Base Context ---\n{rag_context}\n\n"
            
        system_prompt += "Address the user's request appropriately and provide a final answer."

        # 4. Execute the Agent
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_message),
        ]
        
        try:
            result = await self.agent.ainvoke({"messages": messages})
            final_message = result["messages"][-1].content
            return {"response": final_message}
        except Exception as e:
            logger.exception("agent.execution.failed")
            return {"response": f"I encountered an error while processing your request: {e}"}
