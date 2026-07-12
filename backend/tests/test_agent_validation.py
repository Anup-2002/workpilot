import unittest

from app.agents.tool_arguments import arguments_for_tool
from app.agents.routing import should_use_rag
from app.tools.selection import select_tools
from app.prompts.prompt_builder import PromptBuilder
from app.vectorstore.base import RetrievedChunk


class AgentValidationTests(unittest.TestCase):
    def test_prompt_contains_grounding_rules(self):
        prompt = PromptBuilder().build(
            message="What did the report say?",
            recent_messages=[],
            memory=[],
            chunks=[RetrievedChunk(text="Revenue grew 12%.", score=0.9, document_id="doc-1", citation="report chunk 1")],
            tool_outputs=[],
        )

        self.assertIn("Do not invent facts", prompt)
        self.assertIn("Citation: report chunk 1", prompt)
        self.assertIn("If evidence is missing", prompt)

    def test_email_argument_extraction(self):
        args = arguments_for_tool(
            "email",
            "send email to ada@example.com subject: Project update\nPlease share the summary.",
        )

        self.assertEqual(args["recipient"], "ada@example.com")
        self.assertEqual(args["subject"], "Project update")
        self.assertIn("Please share", args["body"])

    def test_calendar_argument_extraction_preserves_context(self):
        args = arguments_for_tool("calendar", "schedule a meeting tomorrow at 10 about roadmap")

        self.assertEqual(args["title"], "schedule a meeting tomorrow at 10 about roadmap")
        self.assertIn("tomorrow at 10", args["when"])
        self.assertIn("roadmap", args["description"])

    def test_general_workspace_question_does_not_use_rag(self):
        self.assertFalse(should_use_rag({"message": "Give me a workspace overview", "intent": "general"}))

    def test_document_question_uses_rag(self):
        self.assertTrue(should_use_rag({"message": "Summarize selected document", "intent": "general"}))
        self.assertTrue(should_use_rag({"message": "What does it say?", "document_id": "doc-1"}))

    def test_tool_action_with_selected_document_does_not_use_rag_unless_document_mentioned(self):
        self.assertFalse(
            should_use_rag(
                {
                    "message": "Prepare me for schedule a meeting tomorrow at 10",
                    "document_id": "doc-1",
                    "selected_tools": ["calendar"],
                }
            )
        )
        self.assertTrue(
            should_use_rag(
                {
                    "message": "Draft an email using the selected document",
                    "document_id": "doc-1",
                    "selected_tools": ["email"],
                }
            )
        )

    def test_recent_email_followup_selects_inbox_not_send_email(self):
        selected = select_tools("Find follow-ups in recent email and create tasks", ["email", "inbox", "calendar", "notes"])

        self.assertIn("inbox", selected)
        self.assertNotIn("email", selected)

    def test_send_email_selects_email(self):
        selected = select_tools("Send email to ada@example.com subject: Hello", ["email", "inbox", "calendar", "notes"])

        self.assertIn("email", selected)


if __name__ == "__main__":
    unittest.main()
