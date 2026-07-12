from collections.abc import Mapping
from typing import Any


def should_use_rag(state: Mapping[str, Any]) -> bool:
    message = str(state.get("message", "")).lower()
    if state.get("selected_tools") and not mentions_document(message):
        return False
    return bool(
        state.get("document_id")
        or state.get("intent") == "document_question"
        or mentions_document(message)
    )


def mentions_document(message: str) -> bool:
    document_terms = (
        "uploaded document",
        "selected document",
        "current document",
        "this document",
        "the document",
        ".pdf",
        ".docx",
        ".txt",
        "resume",
        "report",
    )
    return any(term in message for term in document_terms)
