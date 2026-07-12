import type { DocumentItem, WorkspaceOverview } from "../types/domain";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export async function uploadDocument(file: File): Promise<DocumentItem> {
  const body = new FormData();
  body.append("file", file);
  const response = await fetch(`${API_URL}/api/documents/upload`, {
    method: "POST",
    body,
  });
  if (!response.ok) {
    throw new Error(await response.text());
  }
  return response.json();
}

export async function listDocuments(): Promise<DocumentItem[]> {
  const response = await fetch(`${API_URL}/api/documents`);
  if (!response.ok) {
    throw new Error(await response.text());
  }
  return response.json();
}

export async function deleteDocument(documentId: string): Promise<void> {
  const response = await fetch(`${API_URL}/api/documents/${documentId}`, {
    method: "DELETE",
  });
  if (!response.ok) {
    throw new Error(await response.text());
  }
}

export async function getWorkspaceOverview(): Promise<WorkspaceOverview> {
  const response = await fetch(`${API_URL}/api/workspace/overview`);
  if (!response.ok) {
    throw new Error(await response.text());
  }
  return response.json();
}

export async function getGoogleStatus(): Promise<{
  google_calendar: boolean;
  google_meet: boolean;
  google_tasks: boolean;
  google_maps: boolean;
  oauth_configured: boolean;
  token_exists: boolean;
  maps_key_configured: boolean;
}> {
  const response = await fetch(`${API_URL}/api/google/status`);
  if (!response.ok) {
    return {
      google_calendar: false,
      google_meet: false,
      google_tasks: false,
      google_maps: false,
      oauth_configured: false,
      token_exists: false,
      maps_key_configured: false,
    };
  }
  return response.json();
}

export async function getGoogleCalendarEvents(maxResults = 10): Promise<{
  events: Array<{ id: string; title: string; start: string; htmlLink: string; meetLink: string | null }>;
  connected: boolean;
}> {
  const response = await fetch(`${API_URL}/api/google/calendar/events?max_results=${maxResults}`);
  if (!response.ok) return { events: [], connected: false };
  return response.json();
}

export async function streamChat(
  message: string,
  conversationId: string | null,
  documentId: string | null,
  onConversation: (id: string) => void,
  onToken: (token: string) => void,
): Promise<void> {
  const response = await fetch(`${API_URL}/api/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, conversation_id: conversationId, document_id: documentId }),
  });
  if (!response.ok || !response.body) {
    throw new Error(await response.text());
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let event = "message";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split("\n\n");
    buffer = parts.pop() ?? "";
    for (const part of parts) {
      const lines = part.split("\n");
      const eventLine = lines.find((line) => line.startsWith("event:"));
      if (eventLine) event = eventLine.replace("event:", "").trim();
      
      const dataLines = lines.filter((line) => line.startsWith("data:"));
      if (dataLines.length === 0) continue;
      
      const data = dataLines
        .map((line) => (line.startsWith("data: ") ? line.substring(6) : line.substring(5)))
        .join("\n");

      if (event === "conversation") onConversation(data);
      if (event === "message") onToken(data);
      event = "message";
    }
  }
}
