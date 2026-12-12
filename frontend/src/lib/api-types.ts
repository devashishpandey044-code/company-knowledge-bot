/** Shapes of the backend's JSON responses (kept in sync with backend/app/schemas). */

export type Role = "owner" | "admin" | "member";

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface Me {
  user_id: string;
  email: string;
  full_name: string;
  org_id: string;
  organization_name: string;
  role: Role;
}

export type DocumentStatus = "queued" | "processing" | "ready" | "failed";

export interface DocumentItem {
  id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  status: DocumentStatus;
  error_message: string | null;
  page_count: number | null;
  chunk_count: number | null;
  created_at: string;
}

export interface Usage {
  date: string;
  questions_used: number;
  daily_limit: number;
  remaining: number;
  resets_in_seconds: number;
}

export interface Citation {
  number: number;
  chunk_id: string;
  document_id: string;
  filename: string;
  page_number: number | null;
  snippet: string;
}

export interface ConversationSummary {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations: Citation[];
  answered: boolean | null;
  created_at: string;
}

export interface ConversationDetail extends ConversationSummary {
  messages: ChatMessage[];
}

export interface Member {
  user_id: string;
  email: string;
  full_name: string;
  role: Role;
  joined_at: string;
}

export type AssignableRole = Exclude<Role, "owner">;

export interface CreatedInvite {
  invite_id: string;
  email: string;
  role: AssignableRole;
  token: string;
  expires_at: string;
}

export interface PendingInvite {
  invite_id: string;
  email: string;
  role: AssignableRole;
  created_at: string;
  expires_at: string;
}

export interface InvitePreview {
  organization_name: string;
  email: string;
  role: AssignableRole;
  expires_at: string;
}
