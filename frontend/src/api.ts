import type {
  ChatResponse,
  ConversationDetail,
  ConversationSummary,
  Department,
  DocumentInfo,
  TokenResponse,
  User,
  VectorBackend,
  Visibility
} from "./types";

const TOKEN_KEY = "orgrag.token";

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  localStorage.removeItem(TOKEN_KEY);
}

function extractError(data: unknown, fallback: string): string {
  if (data && typeof data === "object" && "detail" in data) {
    const detail = (data as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      const messages = detail
        .map((item) =>
          item && typeof item === "object" && "msg" in item
            ? String((item as { msg: unknown }).msg)
            : ""
        )
        .filter(Boolean);
      if (messages.length) return messages.join("; ");
    }
  }
  return fallback;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  headers.set("Accept", "application/json");

  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  if (options.body && typeof options.body === "string") {
    headers.set("Content-Type", "application/json");
  }

  let response: Response;
  try {
    response = await fetch(`/api${path}`, { ...options, headers });
  } catch {
    throw new ApiError("Cannot reach the server. Check that the backend is running.", 0);
  }

  if (response.status === 401 && token) {
    clearToken();
    window.dispatchEvent(new Event("orgrag:unauthorized"));
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(
      extractError(data, `Request failed (${response.status})`),
      response.status
    );
  }
  return data as T;
}

export async function loginRequest(email: string, password: string): Promise<TokenResponse> {
  const body = new URLSearchParams({ username: email, password });
  let response: Response;
  try {
    response = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body
    });
  } catch {
    throw new ApiError("Cannot reach the server. Check that the backend is running.", 0);
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(extractError(data, "Login failed"), response.status);
  }
  return data as TokenResponse;
}

export const api = {
  me: () => request<User>("/auth/me"),

  departments: () => request<Department[]>("/departments"),
  createDepartment: (payload: {
    name: string;
    description: string;
    backend: VectorBackend;
  }) =>
    request<Department>("/departments", {
      method: "POST",
      body: JSON.stringify(payload)
    }),
  deleteDepartment: (id: number) =>
    request<void>(`/departments/${id}`, { method: "DELETE" }),

  documents: (departmentId: number) =>
    request<DocumentInfo[]>(`/departments/${departmentId}/documents`),
  uploadDocument: (departmentId: number, file: File, visibility: Visibility) => {
    const form = new FormData();
    form.append("file", file);
    form.append("visibility", visibility);
    return request<DocumentInfo>(`/departments/${departmentId}/documents`, {
      method: "POST",
      body: form
    });
  },
  deleteDocument: (id: number) =>
    request<void>(`/documents/${id}`, { method: "DELETE" }),

  users: () => request<User[]>("/admin/users"),
  createUser: (payload: {
    email: string;
    full_name: string;
    password: string;
    role: string;
    department_ids: number[];
  }) =>
    request<User>("/admin/users", {
      method: "POST",
      body: JSON.stringify(payload)
    }),
  updateUser: (
    id: number,
    payload: { role?: string; is_active?: boolean; department_ids?: number[] }
  ) =>
    request<User>(`/admin/users/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload)
    }),

  conversations: () => request<ConversationSummary[]>("/conversations"),
  conversation: (id: number) => request<ConversationDetail>(`/conversations/${id}`),
  deleteConversation: (id: number) =>
    request<void>(`/conversations/${id}`, { method: "DELETE" }),

  chat: (payload: { message: string; conversation_id: number | null }) =>
    request<ChatResponse>("/chat", {
      method: "POST",
      body: JSON.stringify(payload)
    })
};
