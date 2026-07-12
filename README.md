# WorkPilot

WorkPilot is a production-minded prototype for an office productivity assistant. It includes chat, document upload, retrieval over uploaded files, conversation history, short-term memory, and a pluggable tool system for email, calendar, notes, search, calculator, and document actions.

## Product Objective

WorkPilot is designed as a unified productivity layer across an office suite. The assistant understands the current conversation, selected document, recent memory, user request, and available tools so users can retrieve information, generate content, and automate work from one place.

Current experience:

- Natural text chat with streaming responses.
- Browser voice input through the Web Speech API when supported by the user’s browser.
- Contextual action chips that adapt to the selected document or current workspace state.
- Document-aware RAG over uploaded PDF, DOCX, and TXT files.
- Agent workflow for intent detection, planning, context loading, memory loading, tool selection, RAG retrieval, prompt building, LLM execution, and response formatting.
- Productivity actions for email, calendar, notes, search, calculator, and document work.

Roadmap for a full office-suite rollout:

- Embed the assistant inside editor, spreadsheet, mail, calendar, and notes surfaces.
- Add OAuth connectors for Google Workspace and Microsoft 365 calendar/mail APIs.
- Add voice output and app-specific contextual actions such as “summarize this sheet,” “rewrite this paragraph,” and “schedule from this email.”

## Stack

- Backend: Python 3.12, FastAPI, LangGraph, SQLAlchemy, Alembic, Pydantic v2
- Storage: PostgreSQL, Redis, Qdrant
- Frontend: React, TypeScript, Vite, Tailwind CSS
- Infra: Docker Compose, environment configuration, structured logs, health checks

## Run

```bash
cp .env.example .env
docker compose up --build
```

Open:

- Web: http://localhost:5173
- API docs: http://localhost:8000/docs

If Redis ever fails with `exec format error`, pull a fresh pinned image and recreate the stack:

```bash
docker compose down
docker compose pull redis
docker compose up --build
```

The default `LLM_PROVIDER=local` returns deterministic responses so the project runs without secrets. Add a provider implementation under `backend/app/services/llm.py` and switch the environment variable when a hosted model is available.

## OpenAI Setup

The backend supports OpenAI through the Responses API. Set:

```env
LLM_PROVIDER=openai
OPENAI_API_KEY=your_openai_api_key
OPENAI_MODEL=gpt-4o-mini
```

If the key is missing or OpenAI returns an error, the app falls back to the local deterministic response instead of breaking the chat workflow.

## Gemini Fallback

The backend supports Gemini through the Google Gemini API. Keep `LLM_PROVIDER=local` for offline demo mode, or set:

```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-3.5-flash
```

If the key is missing or Gemini returns an error, the app falls back to the local deterministic response instead of breaking the chat workflow.

## Tool Connections

- Notes are persisted in PostgreSQL through the `notes` table and can be read at `GET /api/notes`.
- Calendar events are persisted in PostgreSQL and exported as real `.ics` files. List events with `GET /api/calendar/events` and download one with `GET /api/calendar/events/{event_id}/ics`.
- Email can send through SMTP when configured. Otherwise, the app stores a draft/attempt record.

## Integration Matrix

| Capability | Current implementation | Required credentials | Notes |
| --- | --- | --- | --- |
| OpenAI LLM | Real Responses API provider with local fallback | `OPENAI_API_KEY`, `OPENAI_MODEL` | Set `LLM_PROVIDER=openai` for interview-quality reasoning. |
| Gemini LLM | Real Gemini provider with local fallback | `GEMINI_API_KEY`, `GEMINI_MODEL` | Use only with a key/project that has Gemini API access. |
| Email send | Real SMTP send plus delivery records | `EMAIL_PROVIDER=smtp`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL` | Gmail requires an app password. |
| Email inbox | Real IMAP recent inbox read | `IMAP_HOST`, `IMAP_PORT`, `IMAP_USERNAME`, `IMAP_PASSWORD` | Enables inbox overview and follow-up suggestions. |
| Notes | Real PostgreSQL notes | App database | No external API needed. |
| Calendar | Real PostgreSQL events plus `.ics` export | App database, optional `CALENDAR_ORGANIZER_EMAIL` | Imports into Google/Outlook/Apple Calendar. Direct Google Calendar OAuth is planned, not required for current ICS workflow. |
| Document RAG | PDF/DOCX/TXT extraction, local embeddings, Qdrant retrieval | Qdrant service | RAG only runs for document-scoped requests to avoid hallucination. |
| Voice input | Browser Web Speech API | Browser support and microphone permission | Works in supported browsers; no backend key required. |
| Google Meet | Planned via Google Calendar conference data | Google OAuth client, Calendar API scopes | Not implemented yet. Current workaround: create ICS event with meeting details. |
| Google Keep/Notes | Planned connector | Google OAuth and Keep API availability | Current notes are first-party PostgreSQL notes. |
| Google Maps | Planned connector | Google Maps API key | Useful for travel/location actions, not needed for office assistant core. |
| Microsoft 365 | Planned OAuth connector | Azure app registration, Graph API scopes | Would replace/augment SMTP, IMAP, and ICS with Graph Mail/Calendar. |

Normal assistant controls included:

- New chat
- Clear chat
- Deselect document
- Remove document and clean its indexed Qdrant chunks
- Workspace overview refresh
- Health/readiness diagnostics at `GET /health/ready`

To send real email, set:

```env
EMAIL_PROVIDER=smtp
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your_email@gmail.com
SMTP_PASSWORD=your_app_password
SMTP_FROM_EMAIL=your_email@gmail.com
SMTP_USE_TLS=true
IMAP_HOST=imap.gmail.com
IMAP_PORT=993
IMAP_USERNAME=your_email@gmail.com
IMAP_PASSWORD=your_app_password
```

For Gmail, use an app password rather than your normal account password. SMTP sends mail; IMAP lets the assistant read recent inbox messages for overviews and follow-up suggestions. Outlook, SendGrid, Mailgun, and other providers work with their own host, username, and password.

The workspace overview endpoint powers the right-side assistant panel:

```text
GET /api/workspace/overview
```

It returns recent inbox messages, upcoming calendar events, notes, document count, suggested actions, and provider configuration status.

## API

- `POST /api/chat/stream` streams chat responses
- `POST /api/documents/upload` uploads PDF, DOCX, or TXT
- `GET /api/documents` lists documents
- `POST /api/documents/{document_id}/ask` asks against one document
- `GET /api/conversations/{conversation_id}` returns history
- `GET /health` checks service dependencies

## Architecture

Routes only validate requests and delegate. Business workflows live in services and agents:

- `agents/graph.py` owns the LangGraph workflow
- `services/chat_service.py` coordinates persistence and streaming
- `services/document_service.py` handles extraction, chunking, embedding, and indexing
- `tools/` exposes a common interface for all tools
- `memory/` manages Redis-backed short-term context
- `repositories/` isolates PostgreSQL access
