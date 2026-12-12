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
