export type Role = "user" | "assistant";

export interface ChatMessage {
  id: string;
  role: Role;
  content: string;
}

export interface DocumentItem {
  id: string;
  filename: string;
  content_type: string;
  created_at: string;
}

export interface NoteItem {
  id: string;
  title: string;
  body: string;
  created_at: string;
}

export interface CalendarEventItem {
  id: string;
  title: string;
  description: string;
  starts_at: string;
  ends_at: string;
  location: string | null;
  attendees: string[];
  ics_path: string;
}

export interface InboxMessageItem {
  subject: string;
  sender: string;
  date: string;
  preview: string;
}

export interface WorkspaceOverview {
  documents: number;
  notes: NoteItem[];
  upcoming_events: CalendarEventItem[];
  inbox: InboxMessageItem[];
  suggested_actions: string[];
  configured: Record<string, boolean>;
  active_provider: string;
}
