import { FormEvent, ReactNode, useEffect, useMemo, useState } from "react";
import {
  Bot,
  Calendar,
  Clock3,
  FileText,
  LayoutDashboard,
  Mail,
  Map,
  Menu,
  Mic,
  NotebookPen,
  PanelRight,
  Search,
  Send,
  Sparkles,
  Trash2,
  Upload,
  Video,
  X,
} from "lucide-react";
import ReactMarkdown from "react-markdown";
import { deleteDocument, getGoogleCalendarEvents, getGoogleStatus, getWorkspaceOverview, listDocuments, streamChat, uploadDocument } from "./api/client";
import type { ChatMessage, DocumentItem, WorkspaceOverview } from "./types/domain";

type GoogleStatus = {
  google_calendar: boolean;
  google_meet: boolean;
  google_tasks: boolean;
  google_maps: boolean;
  oauth_configured: boolean;
  token_exists: boolean;
  maps_key_configured: boolean;
};

type GoogleCalendarEvent = {
  id: string;
  title: string;
  start: string;
  htmlLink: string;
  meetLink: string | null;
};

const starterMessages: ChatMessage[] = [
  {
    id: "welcome",
    role: "assistant",
    content:
      "Welcome to WorkPilot. I can work across documents, mail, calendar, notes, search, and calculations. Upload a file or ask for an action.",
  },
];

export function App() {
  const [messages, setMessages] = useState<ChatMessage[]>(starterMessages);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [selectedDocumentId, setSelectedDocumentId] = useState<string | null>(null);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [isListening, setIsListening] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [overview, setOverview] = useState<WorkspaceOverview | null>(null);
  const [activeRecognition, setActiveRecognition] = useState<any | null>(null);
  const [leftSidebarOpen, setLeftSidebarOpen] = useState(false);
  const [rightSidebarOpen, setRightSidebarOpen] = useState(false);
  const [googleStatus, setGoogleStatus] = useState<GoogleStatus | null>(null);
  const [googleEvents, setGoogleEvents] = useState<GoogleCalendarEvent[]>([]);

  const selectedDocument = useMemo(
    () => documents.find((document) => document.id === selectedDocumentId),
    [documents, selectedDocumentId],
  );

  const contextualActions = useMemo(
    () =>
      selectedDocument
        ? [
            `Summarize ${selectedDocument.filename} and cite the source`,
            `Draft an email to team@example.com subject: Summary of ${selectedDocument.filename}`,
            `Save key decisions from ${selectedDocument.filename} as a Google Task`,
          ]
        : [
            "Draft an email to team@example.com subject: Project update",
            "Schedule a team standup tomorrow at 10am with a Google Meet link",
            "Save this as a Google Task: follow up on uploaded files",
            "How do I get from Pune to Mumbai?",
          ],
    [selectedDocument],
  );

  useEffect(() => {
    refreshWorkspace()
      .catch(() => setError("Backend is not reachable. Start Docker and refresh the page."));
    // Load Google status independently so a missing key doesn't break the page
    getGoogleStatus().then(setGoogleStatus).catch(() => {});
  }, []);

  async function refreshWorkspace() {
    const [documentList, workspace] = await Promise.all([listDocuments(), getWorkspaceOverview()]);
    setDocuments(documentList);
    setOverview(workspace);
    // Refresh Google Calendar events if connected
    getGoogleStatus().then((status) => {
      setGoogleStatus(status);
      if (status.google_calendar) {
        getGoogleCalendarEvents(5).then((r) => setGoogleEvents(r.events)).catch(() => {});
      }
    }).catch(() => {});
  }

  async function sendMessage(text: string) {
    const trimmed = text.trim();
    if (!trimmed || isStreaming) return;
    setInput("");
    setError(null);
    const assistantId = crypto.randomUUID();
    setMessages((current) => [
      ...current,
      { id: crypto.randomUUID(), role: "user", content: trimmed },
      { id: assistantId, role: "assistant", content: "" },
    ]);
    setIsStreaming(true);
    try {
      await streamChat(
        trimmed,
        conversationId,
        selectedDocumentId,
        setConversationId,
        (token) => {
          setMessages((current) =>
            current.map((message) =>
              message.id === assistantId ? { ...message, content: message.content + token } : message,
            ),
          );
        },
      );
    } catch {
      setError("The request failed. Check API logs and provider credentials.");
      setMessages((current) =>
        current.map((message) =>
          message.id === assistantId
            ? { ...message, content: "I could not complete that request. The backend or provider credentials need attention." }
            : message,
        ),
      );
    } finally {
      setIsStreaming(false);
      void refreshWorkspace();
    }
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    void sendMessage(input);
  }

  function resetChat() {
    setConversationId(null);
    setInput("");
    setMessages(starterMessages);
    setError(null);
  }

  function clearChatOnly() {
    setInput("");
    setMessages([]);
    setError(null);
  }

  async function removeSelectedDocument() {
    if (!selectedDocumentId) return;
    setError(null);
    try {
      await deleteDocument(selectedDocumentId);
      setSelectedDocumentId(null);
      await refreshWorkspace();
    } catch {
      setError("Could not remove document. Check /api/documents/{document_id} logs.");
    }
  }

  async function handleUpload(file: File | undefined) {
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      const document = await uploadDocument(file);
      setDocuments((current) => [document, ...current]);
      setSelectedDocumentId(document.id);
      void refreshWorkspace();
    } catch {
      setError("Upload failed. Use PDF, DOCX, or TXT and check API logs.");
    } finally {
      setUploading(false);
    }
  }

  function toggleVoiceInput() {
    const SpeechRecognition = (window as any).SpeechRecognition ?? (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) return;

    if (isListening) {
      if (activeRecognition) {
        try {
          activeRecognition.stop();
        } catch (e) {
          console.error(e);
        }
      }
      setIsListening(false);
      setActiveRecognition(null);
      return;
    }

    const rec = new SpeechRecognition();
    rec.lang = "en-US";
    rec.interimResults = false;
    rec.maxAlternatives = 1;
    rec.onstart = () => {
      setIsListening(true);
      setActiveRecognition(rec);
    };
    rec.onend = () => {
      setIsListening(false);
      setActiveRecognition(null);
    };
    rec.onerror = () => {
      setIsListening(false);
      setActiveRecognition(null);
    };
    rec.onresult = (event: any) => {
      const transcript = event.results[0]?.[0]?.transcript ?? "";
      setInput((current) => `${current} ${transcript}`.trim());
    };
    try {
      rec.start();
    } catch (e) {
      console.error(e);
    }
  }

  return (
    <main className="min-h-screen bg-gradient-to-br from-slate-50 via-slate-100/50 to-blue-50/30 text-slate-900 overflow-x-hidden">
      {/* Sidebar Backdrops */}
      {leftSidebarOpen && (
        <div 
          className="fixed inset-0 z-40 bg-slate-950/20 backdrop-blur-sm xl:hidden transition-all duration-300"
          onClick={() => setLeftSidebarOpen(false)}
        />
      )}
      {rightSidebarOpen && (
        <div 
          className="fixed inset-0 z-40 bg-slate-950/20 backdrop-blur-sm xl:hidden transition-all duration-300"
          onClick={() => setRightSidebarOpen(false)}
        />
      )}

      <div className="grid min-h-screen grid-cols-1 xl:grid-cols-[320px_1fr_340px] relative">
        <aside className={`fixed inset-y-0 left-0 z-50 w-[300px] border-r border-slate-200/80 bg-white/95 p-5 backdrop-blur-md transition-transform duration-300 xl:static xl:w-auto xl:translate-x-0 xl:z-auto ${
          leftSidebarOpen ? "translate-x-0 shadow-2xl" : "-translate-x-full"
        }`}>
          {/* Close button for mobile */}
          <div className="flex xl:hidden justify-end mb-2">
            <button 
              type="button" 
              onClick={() => setLeftSidebarOpen(false)}
              className="p-1.5 rounded-lg hover:bg-slate-100 text-slate-500 transition"
            >
              <X size={18} />
            </button>
          </div>
          <div className="mb-6 flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br from-slate-900 to-slate-800 text-white shadow-md">
              <Sparkles size={21} className="text-blue-400" />
            </div>
            <div>
              <h1 className="text-2xl font-bold tracking-tight bg-gradient-to-r from-slate-900 to-slate-700 bg-clip-text text-transparent">WorkPilot</h1>
              <p className="text-xs text-slate-500 font-medium">Unified office assistant</p>
            </div>
          </div>

          <label className="flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed border-blue-300 bg-blue-50/50 hover:bg-blue-50/80 px-3 py-4 text-sm font-semibold text-blue-800 hover:border-blue-500 hover:shadow-sm transition-all duration-200">
            <Upload size={18} className="text-blue-600" />
            {uploading ? "Indexing document..." : "Upload PDF, DOCX, TXT"}
            <input className="hidden" type="file" accept=".pdf,.docx,.txt" onChange={(event) => handleUpload(event.target.files?.[0])} />
          </label>

          <div className="mt-3 grid grid-cols-2 gap-2">
            <button
              type="button"
              onClick={resetChat}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-600 hover:shadow-sm active:scale-95 transition-all duration-150"
            >
              New chat
            </button>
            <button
              type="button"
              onClick={clearChatOnly}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-600 hover:shadow-sm active:scale-95 transition-all duration-150"
            >
              Clear chat
            </button>
          </div>

          <section className="mt-6">
            <SectionTitle icon={<FileText size={16} className="text-slate-500" />} label="Knowledge" />
            {selectedDocument && (
              <div className="mb-3 flex gap-2">
                <button
                  type="button"
                  onClick={() => setSelectedDocumentId(null)}
                  className="flex flex-1 items-center justify-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition"
                >
                  <X size={13} />
                  Deselect
                </button>
                <button
                  type="button"
                  onClick={() => void removeSelectedDocument()}
                  className="flex flex-1 items-center justify-center gap-1 rounded-lg border border-red-200 bg-red-50 px-2 py-2 text-xs font-semibold text-red-700 hover:bg-red-100/50 transition"
                >
                  <Trash2 size={13} />
                  Remove
                </button>
              </div>
            )}
            <div className="space-y-2">
              {documents.length === 0 ? (
                <div className="rounded-xl border border-slate-200 bg-slate-50/50 p-4 text-xs leading-5 text-slate-600">
                  Upload a report, resume, policy, or brief. It will be chunked, embedded, and indexed in Qdrant.
                </div>
              ) : (
                documents.map((document) => (
                  <button
                    key={document.id}
                    onClick={() => setSelectedDocumentId(document.id)}
                    className={`w-full rounded-xl border px-3 py-3 text-left text-sm transition-all duration-200 ${
                      selectedDocumentId === document.id
                        ? "border-blue-500 bg-blue-50/80 shadow-md shadow-blue-500/5 scale-[1.01]"
                        : "border-slate-200 bg-white hover:border-slate-300 hover:shadow-sm"
                    }`}
                  >
                    <span className="block truncate font-semibold text-slate-800">{document.filename}</span>
                    <span className="text-[10px] font-medium text-slate-400">{new Date(document.created_at).toLocaleDateString()}</span>
                  </button>
                ))
              )}
            </div>
          </section>

          <section className="mt-6">
            <SectionTitle icon={<PanelRight size={16} className="text-slate-500" />} label="Connected tools" />
            <div className="grid grid-cols-2 gap-2 text-xs">
              <ToolPill icon={<Mail size={14} className="text-slate-500" />} label="SMTP Mail" />
              <ToolPill icon={<Calendar size={14} className="text-slate-500" />} label="Calendar ICS" />
              <ToolPill icon={<NotebookPen size={14} className="text-slate-500" />} label="SQL Notes" />
              <ToolPill icon={<Search size={14} className="text-slate-500" />} label="RAG Search" />
            </div>
          </section>

          <section className="mt-5">
            <SectionTitle icon={<span className="text-base">🔗</span>} label="Google services" />
            <div className="grid grid-cols-1 gap-2 text-xs">
              <GoogleServiceBadge icon={<Calendar size={13} />} label="Google Calendar" connected={googleStatus?.google_calendar ?? false} />
              <GoogleServiceBadge icon={<Video size={13} />} label="Google Meet" connected={googleStatus?.google_meet ?? false} />
              <GoogleServiceBadge icon={<NotebookPen size={13} />} label="Google Tasks" connected={googleStatus?.google_tasks ?? false} />
              <GoogleServiceBadge icon={<Map size={13} />} label="Google Maps" connected={googleStatus?.google_maps ?? false} />
            </div>
            {!googleStatus?.oauth_configured && (
              <p className="mt-2 text-[10px] text-amber-600 font-medium leading-tight">
                Add GOOGLE_CREDENTIALS_JSON + GOOGLE_MAPS_API_KEY to .env to connect.
              </p>
            )}
          </section>
        </aside>

        <section className="flex min-h-screen flex-col">
          <header className="border-b border-slate-100 bg-white/80 px-5 py-4 backdrop-blur-md shadow-sm">
            <div className="mx-auto max-w-5xl">
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <button
                    type="button"
                    onClick={() => setLeftSidebarOpen(true)}
                    className="xl:hidden p-2 rounded-xl text-slate-500 hover:bg-slate-100 hover:text-slate-800 transition"
                    title="Menu"
                  >
                    <Menu size={20} />
                  </button>
                  <div>
                    <div className="flex items-center gap-2 text-sm font-semibold text-blue-700">
                      <Bot size={17} className="animate-bounce" />
                      Assistant workspace
                    </div>
                    <h2 className="mt-1 text-xl font-bold tracking-tight text-slate-900">
                      {selectedDocument ? `Working with ${selectedDocument.filename}` : "Ask, retrieve, generate, automate"}
                    </h2>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <div className="rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-bold text-emerald-700">
                    {overview?.active_provider ? `LLM: ${overview.active_provider}` : "Live backend"}
                  </div>
                  <button
                    type="button"
                    onClick={() => setRightSidebarOpen(true)}
                    className="xl:hidden p-2 rounded-xl text-slate-500 hover:bg-slate-100 hover:text-slate-800 transition"
                    title="Dashboard feed"
                  >
                    <LayoutDashboard size={20} />
                  </button>
                </div>
              </div>

              <div className="mt-4 flex flex-wrap gap-2">
                {[...(overview?.suggested_actions ?? []), ...contextualActions].slice(0, 6).map((action) => (
                  <button
                    key={action}
                    type="button"
                    onClick={() => void sendMessage(action)}
                    className="rounded-full border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 shadow-sm hover:border-blue-400 hover:text-blue-700 hover:shadow-md hover:scale-[1.02] active:scale-95 transition-all duration-150"
                  >
                    {action}
                  </button>
                ))}
              </div>
            </div>
          </header>

          {error && (
            <div className="border-b border-amber-200 bg-amber-50 px-5 py-3 text-sm font-semibold text-amber-800">
              {error}
            </div>
          )}

          <div className="flex-1 overflow-y-auto px-4 py-6">
            <div className="mx-auto flex max-w-5xl flex-col gap-4">
              {messages.map((message) => (
                <article key={message.id} className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}>
                  <div
                    className={`max-w-[86%] rounded-2xl px-5 py-4 text-sm leading-6 shadow-md ${
                      message.role === "user"
                        ? "bg-gradient-to-r from-blue-600 to-indigo-600 text-white shadow-blue-500/10"
                        : "border border-slate-100/50 bg-white text-slate-800 hover:shadow-md transition-shadow duration-200"
                    }`}
                  >
                    {message.content ? <ReactMarkdown>{message.content}</ReactMarkdown> : <span className="typing">Working</span>}
                  </div>
                </article>
              ))}
            </div>
          </div>

          <form onSubmit={handleSubmit} className="border-t border-slate-200/60 bg-white/95 p-4 backdrop-blur">
            <div className="mx-auto flex max-w-5xl gap-2">
              <div className="relative flex-1">
                <textarea
                  value={input}
                  onChange={(event) => setInput(event.target.value)}
                  placeholder={isListening ? "" : "Ask about a document, send email, schedule calendar, save notes, travel plan, calculate..."}
                  className="min-h-[58px] w-full resize-none rounded-2xl border border-slate-200 bg-slate-50/80 px-4 py-3 text-sm outline-none focus:border-blue-500 focus:bg-white focus:shadow-inner transition-all duration-200"
                />
                {isListening && (
                  <div className="absolute inset-y-0 left-4 flex items-center gap-3 pointer-events-none text-red-500 bg-slate-50/95 pr-4 rounded-xl">
                    <div className="soundwave">
                      <div className="soundwave-bar"></div>
                      <div className="soundwave-bar"></div>
                      <div className="soundwave-bar"></div>
                      <div className="soundwave-bar"></div>
                    </div>
                    <span className="text-xs font-semibold animate-pulse">Listening... Click the mic button to stop</span>
                  </div>
                )}
              </div>
              <IconButton
                label="Voice input"
                disabled={isStreaming || !((window as any).SpeechRecognition ?? (window as any).webkitSpeechRecognition)}
                onClick={toggleVoiceInput}
              >
                <Mic size={19} className={isListening ? "text-red-500 animate-pulse" : "text-slate-500 hover:text-slate-800 transition"} />
              </IconButton>
              <button
                type="submit"
                disabled={isStreaming || !input.trim()}
                className="flex h-[58px] w-[58px] items-center justify-center rounded-2xl bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-white shadow-sm disabled:cursor-not-allowed disabled:opacity-50 transition-all duration-200 active:scale-95"
                aria-label="Send"
              >
                <Send size={19} />
              </button>
            </div>
          </form>
        </section>

        <aside className={`fixed inset-y-0 right-0 z-50 w-[320px] border-l border-slate-200/80 bg-white/95 p-5 backdrop-blur-md transition-transform duration-300 xl:static xl:w-auto xl:translate-x-0 xl:z-auto overflow-y-auto ${
          rightSidebarOpen ? "translate-x-0 shadow-2xl" : "translate-x-full"
        }`}>
          {/* Close button for mobile */}
          <div className="flex xl:hidden justify-between items-center mb-4 pb-2 border-b border-slate-100">
            <span className="font-bold text-slate-800">Workspace Feed</span>
            <button 
              type="button" 
              onClick={() => setRightSidebarOpen(false)}
              className="p-1.5 rounded-lg hover:bg-slate-100 text-slate-500 transition"
            >
              <X size={18} />
            </button>
          </div>

          <div className="mt-6">
            <SectionTitle icon={<Mail size={16} className="text-slate-500" />} label="Recent inbox" />
            <div className="space-y-2">
              {overview?.inbox.length ? (
                overview.inbox.map((item) => (
                  <button
                    key={`${item.date}-${item.subject}`}
                    onClick={() => void sendMessage(`Summarize this email and suggest next actions: ${item.subject} from ${item.sender}. ${item.preview}`)}
                    className="w-full rounded-xl border border-slate-100 bg-white p-3 text-left hover:border-blue-400 hover:shadow-md hover:scale-[1.01] transition-all duration-200"
                  >
                    <div className="truncate text-sm font-semibold text-slate-800">{item.subject}</div>
                    <div className="truncate text-xs text-slate-400 font-medium">{item.sender}</div>
                    <p className="mt-1 line-clamp-2 text-xs text-slate-500">{item.preview || "No preview available"}</p>
                  </button>
                ))
              ) : (
                <div className="rounded-xl border border-slate-200 bg-slate-50/50 p-3 text-xs text-slate-500">
                  Connect IMAP to show recent mail here.
                </div>
              )}
            </div>
          </div>

          <div className="mt-6">
            <SectionTitle icon={<Calendar size={16} className="text-slate-500" />} label="Upcoming calendar" />
            <div className="space-y-2">
              {/* Google Calendar events (real) */}
              {googleEvents.length > 0 && googleEvents.map((event) => (
                <div
                  key={event.id}
                  className="w-full rounded-xl border border-green-100 bg-green-50/60 p-3 text-left"
                >
                  <div className="flex items-start justify-between gap-1">
                    <div className="truncate text-sm font-semibold text-slate-800">{event.title}</div>
                    <span className="shrink-0 rounded-full bg-green-100 px-1.5 py-0.5 text-[9px] font-bold text-green-700">GOOGLE</span>
                  </div>
                  <div className="text-xs text-slate-400 font-medium">{event.start ? new Date(event.start).toLocaleString() : ""}</div>
                  <div className="mt-1.5 flex gap-2">
                    {event.htmlLink && (
                      <a href={event.htmlLink} target="_blank" rel="noreferrer"
                        className="text-[10px] font-bold text-blue-600 hover:underline">
                        Open Calendar
                      </a>
                    )}
                    {event.meetLink && (
                      <a href={event.meetLink} target="_blank" rel="noreferrer"
                        className="text-[10px] font-bold text-emerald-600 hover:underline flex items-center gap-0.5">
                        <Video size={10} /> Join Meet
                      </a>
                    )}
                  </div>
                </div>
              ))}
              {/* Local ICS events */}
              {overview?.upcoming_events.length ? (
                overview.upcoming_events.map((event) => (
                  <button
                    key={event.id}
                    onClick={() => void sendMessage(`Prepare me for this meeting: ${event.title}. ${event.description}`)}
                    className="w-full rounded-xl border border-slate-100 bg-white p-3 text-left hover:border-blue-400 hover:shadow-md hover:scale-[1.01] transition-all duration-200"
                  >
                    <div className="truncate text-sm font-semibold text-slate-800">{event.title}</div>
                    <div className="text-xs text-slate-400 font-medium">{new Date(event.starts_at).toLocaleString()}</div>
                  </button>
                ))
              ) : googleEvents.length === 0 ? (
                <div className="rounded-xl border border-slate-200 bg-slate-50/50 p-3 text-xs text-slate-500">
                  Ask WorkPilot to schedule a meeting and it will appear here.
                </div>
              ) : null}
            </div>
          </div>

          <div className="mt-6">
            <SectionTitle icon={<NotebookPen size={16} className="text-slate-500" />} label="Notes" />
            <div className="space-y-2">
              {overview?.notes.length ? (
                overview.notes.map((note) => (
                  <button
                    key={note.id}
                    onClick={() => void sendMessage(`Turn this note into next actions: ${note.title}. ${note.body}`)}
                    className="w-full rounded-xl border border-slate-100 bg-white p-3 text-left hover:border-blue-400 hover:shadow-md hover:scale-[1.01] transition-all duration-200"
                  >
                    <div className="truncate text-sm font-semibold text-slate-800">{note.title}</div>
                    <p className="mt-1 line-clamp-2 text-xs text-slate-500">{note.body}</p>
                  </button>
                ))
              ) : (
                <div className="rounded-xl border border-slate-200 bg-slate-50/50 p-3 text-xs text-slate-500">
                  Ask WorkPilot to save notes from chats, emails, or documents.
                </div>
              )}
            </div>
          </div>

          <div className="mt-6 rounded-xl bg-gradient-to-br from-slate-900 via-slate-950 to-slate-900 p-4 text-white shadow-md">
            <div className="flex items-center gap-2 text-sm font-semibold text-blue-400">
              <Clock3 size={16} />
              Agent workflow
            </div>
            <ol className="mt-3 space-y-2 text-xs text-slate-300 font-medium">
              <li>1. Detect intent and plan steps</li>
              <li>2. Load conversation, Redis memory, and selected document</li>
              <li>3. Route: local tools / Google tools / RAG</li>
              <li>4. Execute tools — Google Calendar, Tasks, Maps</li>
              <li>5. Merge outputs → Call LLM with context</li>
            </ol>
          </div>

          <div className="mt-6 rounded-xl border border-slate-100 bg-slate-50/60 p-4">
            <div className="text-sm font-semibold text-slate-800">Connected status</div>
            <div className="mt-1 text-xs text-slate-400 font-medium">Active LLM: {overview?.active_provider ?? "unknown"}</div>
            <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
              {["openai", "smtp", "imap", "gemini"].map((key) => (
                <div key={key} className="flex items-center justify-between rounded-lg bg-white border border-slate-100 px-2 py-2 hover:shadow-sm transition">
                  <span className="uppercase font-bold text-slate-500">{key}</span>
                  <span className={overview?.configured[key] ? "text-emerald-600 font-bold" : "text-amber-500 font-bold"}>
                    {overview?.configured[key] ? "Ready" : "Missing"}
                  </span>
                </div>
              ))}
            </div>
            {/* Google services status row */}
            <div className="mt-2 border-t border-slate-200 pt-2 grid grid-cols-2 gap-2 text-xs">
              {[
                { key: "google_calendar", label: "GCal" },
                { key: "google_meet",     label: "Meet" },
                { key: "google_tasks",    label: "Tasks" },
                { key: "google_maps",     label: "Maps" },
              ].map(({ key, label }) => (
                <div key={key} className="flex items-center justify-between rounded-lg bg-white border border-slate-100 px-2 py-2 hover:shadow-sm transition">
                  <span className="font-bold text-slate-500">{label}</span>
                  <span className={(googleStatus as any)?.[key] ? "text-emerald-600 font-bold" : "text-amber-500 font-bold"}>
                    {(googleStatus as any)?.[key] ? "✓" : "—"}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </aside>
      </div>
    </main>
  );
}

function SectionTitle({ icon, label }: { icon: ReactNode; label: string }) {
  return (
    <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-800">
      {icon}
      {label}
    </div>
  );
}

function ToolPill({ icon, label }: { icon: ReactNode; label: string }) {
  return (
    <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-2 font-semibold text-slate-700">
      {icon}
      {label}
    </div>
  );
}

function GoogleServiceBadge({
  icon,
  label,
  connected,
}: {
  icon: ReactNode;
  label: string;
  connected: boolean;
}) {
  return (
    <div
      className={`flex items-center justify-between rounded-xl border px-3 py-2 text-xs font-semibold transition ${
        connected
          ? "border-green-200 bg-green-50 text-green-800"
          : "border-slate-200 bg-slate-50/60 text-slate-500"
      }`}
    >
      <span className="flex items-center gap-2">
        {icon}
        {label}
      </span>
      <span
        className={`rounded-full px-2 py-0.5 text-[9px] font-bold ${
          connected ? "bg-green-200 text-green-800" : "bg-slate-200 text-slate-500"
        }`}
      >
        {connected ? "CONNECTED" : "NOT SET"}
      </span>
    </div>
  );
}

function IconButton({
  children,
  disabled,
  label,
  onClick,
}: {
  children: ReactNode;
  disabled: boolean;
  label: string;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className="flex h-[58px] w-[58px] items-center justify-center rounded-2xl border border-slate-200 bg-white text-slate-900 shadow-sm disabled:cursor-not-allowed disabled:opacity-50"
      aria-label={label}
      title={label}
    >
      {children}
    </button>
  );
}
