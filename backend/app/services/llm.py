import structlog
from langchain_core.language_models.chat_models import BaseChatModel

from app.config.settings import settings

logger = structlog.get_logger()


def get_chat_model() -> BaseChatModel:
    """
    Returns a configured LangChain Chat Model supporting tool calling.
    Defaults to Gemini if LLM_PROVIDER is not specified or is "gemini",
    otherwise OpenAI.
    """
    provider = settings.llm_provider.lower()
    
    if provider == "openai":
        from langchain_openai import ChatOpenAI
        
        if not settings.openai_api_key:
            logger.warning("llm.openai.missing_key")
            # Fallback to local fake or return an unauthenticated client which will fail gracefully
            return ChatOpenAI(api_key="fake-key-for-local-fallback")
            
        return ChatOpenAI(
            model=settings.openai_model,
            api_key=settings.openai_api_key,
            temperature=0.2,
        )
        
    else:
        from langchain_google_genai import ChatGoogleGenerativeAI
        
        if not settings.gemini_api_key:
            logger.warning("llm.gemini.missing_key")
            # Fallback to local fake or return an unauthenticated client which will fail gracefully
            return ChatGoogleGenerativeAI(model="gemini-1.5-flash", api_key="fake-key-for-local-fallback")
            
        return ChatGoogleGenerativeAI(
            model=settings.gemini_model,
            api_key=settings.gemini_api_key,
            temperature=0.2,
        )
