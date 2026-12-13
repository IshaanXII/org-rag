export interface DepartmentRef {
  id: number;
  name: string;
  slug: string;
}

export type Role = "admin" | "employee";
export type Visibility = "public" | "internal" | "department";
export type VectorBackend = "chroma" | "qdrant" | "pgvector";

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  departments: DepartmentRef[];
}

export interface Department {
  id: number;
  name: string;
  slug: string;
  description: string;
  backend: VectorBackend;
  document_count: number;
  is_member: boolean;
}

export interface Source {
  n: number;
  chunk_id: string;
  document_id: number;
  department: string;
  department_slug: string;
  filename: string;
  chunk_index: number;
  visibility: Visibility;
  snippet: string;
  score: number;
}

export interface ChatMessage {
  id?: number;
  role: "user" | "assistant";
  content: string;
  sources?: Source[];
  agents_used?: string[];
  warnings?: string[];
}

export interface ChatResponse {
  conversation_id: number;
  answer: string;
  sources: Source[];
  agents_used: string[];
  warnings: string[];
}

export interface ConversationSummary {
  id: number;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface ConversationDetail {
  id: number;
  title: string;
  messages: {
    id: number;
    role: "user" | "assistant";
    content: string;
    sources: Source[] | null;
    agents_used: string[] | null;
    warnings: string[] | null;
    created_at: string;
  }[];
}

export interface DocumentInfo {
  id: number;
  department_id: number;
  filename: string;
  content_type: string;
  size_bytes: number;
  visibility: Visibility;
  chunk_count: number;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}
