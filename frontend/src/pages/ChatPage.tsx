import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  Database,
  LogOut,
  Menu,
  MessageSquare,
  Plus,
  Send,
  Shield,
  Sparkles,
  Trash2,
  X
} from "lucide-react";

import { api } from "../api";
import { useAuth } from "../auth";
import { Alert } from "../components/Alert";
import { BrandMark } from "../components/BrandMark";
import { MessageBubble } from "../components/MessageBubble";
import { backendLabel, errorMessage, initials, timeAgo } from "../utils";
import type { ChatMessage, ConversationSummary, Department } from "../types";

const SUGGESTIONS = [
  { title: "What is our leave and vacation policy?", hint: "Human Resources" },
  { title: "How do I claim a travel expense reimbursement?", hint: "Finance & Accounts" },
  { title: "Summarize our data privacy obligations.", hint: "Legal & Compliance" },
  { title: "How do I request VPN access?", hint: "Information Technology" }
];

export function ChatPage() {
  const { user, signOut } = useAuth();
  const [departments, setDepartments] = useState<Department[]>([]);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [conversationId, setConversationId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [loadingConversation, setLoadingConversation] = useState(false);
  const [bootError, setBootError] = useState("");
  const [error, setError] = useState("");
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const bottomRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const refreshConversations = useCallback(async () => {
    try {
      setConversations(await api.conversations());
    } catch {
      // A failed refresh should not interrupt an active conversation.
    }
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([api.departments(), api.conversations()])
      .then(([departmentList, conversationList]) => {
        if (!active) return;
        setDepartments(departmentList);
        setConversations(conversationList);
      })
      .catch((err) => {
        if (active) setBootError(errorMessage(err));
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, sending]);

  useEffect(() => {
    const element = textareaRef.current;
    if (!element) return;
    element.style.height = "auto";
    element.style.height = `${Math.min(element.scrollHeight, 160)}px`;
  }, [input]);

  function startNewConversation() {
    setConversationId(null);
    setMessages([]);
    setError("");
    setSidebarOpen(false);
    setInput("");
    window.setTimeout(() => textareaRef.current?.focus(), 50);
  }

  async function sendMessage(override?: string) {
    const text = (override ?? input).trim();
    if (!text || sending) return;

    setInput("");
    setError("");
    setMessages((previous) => [...previous, { role: "user", content: text }]);
    setSending(true);

    try {
      const response = await api.chat({
        message: text,
        conversation_id: conversationId
      });
      setConversationId(response.conversation_id);
      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          content: response.answer,
          sources: response.sources,
          agents_used: response.agents_used,
          warnings: response.warnings
        }
      ]);
      await refreshConversations();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSending(false);
    }
  }

  async function openConversation(id: number) {
    if (sending) return;
    setLoadingConversation(true);
    setError("");
    setSidebarOpen(false);
    try {
      const detail = await api.conversation(id);
      setConversationId(id);
      setMessages(
        detail.messages.map((message) => ({
          id: message.id,
          role: message.role,
          content: message.content,
          sources: message.sources ?? undefined,
          agents_used: message.agents_used ?? undefined,
          warnings: message.warnings ?? undefined
        }))
      );
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoadingConversation(false);
    }
  }

  async function removeConversation(event: React.MouseEvent, id: number) {
    event.stopPropagation();
    if (!window.confirm("Delete this conversation? This cannot be undone.")) return;
    try {
      await api.deleteConversation(id);
      if (conversationId === id) startNewConversation();
      await refreshConversations();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  function handleKeyDown(event: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void sendMessage();
    }
  }

  const currentTitle =
    conversations.find((conversation) => conversation.id === conversationId)?.title ??
    "New conversation";

  return (
    <div className="chat-page">
      <div
        className={`sidebar-backdrop${sidebarOpen ? " open" : ""}`}
        onClick={() => setSidebarOpen(false)}
      />
      <aside className={`sidebar${sidebarOpen ? " open" : ""}`}>
        <div className="sidebar-head">
          <BrandMark />
          <div>
            <div className="brand-name">OrgRAG</div>
            <div className="brand-sub">Knowledge Hub</div>
          </div>
          <button
            type="button"
            className="sidebar-close"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close menu"
          >
            <X size={18} />
          </button>
        </div>

        <button type="button" className="new-chat-button" onClick={startNewConversation}>
          <Plus size={16} /> New conversation
        </button>

        <div className="recent-label">Recent</div>
        <nav className="conversation-list">
          {conversations.length === 0 && (
            <p className="empty-recent">Your conversations will appear here.</p>
          )}
          {conversations.map((conversation) => (
            <div
              key={conversation.id}
              role="button"
              tabIndex={0}
              className={`conversation-item${
                conversationId === conversation.id ? " active" : ""
              }`}
              onClick={() => void openConversation(conversation.id)}
              onKeyDown={(event) => {
                if (event.key === "Enter") void openConversation(conversation.id);
              }}
            >
              <MessageSquare size={15} />
              <div className="conversation-text">
                <span>{conversation.title}</span>
                <small>{timeAgo(conversation.updated_at)}</small>
              </div>
              <button
                type="button"
                className="conversation-delete"
                onClick={(event) => void removeConversation(event, conversation.id)}
                aria-label={`Delete ${conversation.title}`}
              >
                <Trash2 size={14} />
              </button>
            </div>
          ))}
        </nav>

        <div className="sidebar-footer">
          <div className="user-card">
            <div className="user-avatar">{initials(user?.full_name ?? "You")}</div>
            <div className="user-info">
              <strong>{user?.full_name ?? "User"}</strong>
              <span>{user?.role === "admin" ? "Administrator" : "Employee"}</span>
            </div>
          </div>
          {user?.role === "admin" && (
            <Link to="/admin" className="sidebar-link">
              <Shield size={15} /> Admin console
            </Link>
          )}
          <button type="button" className="sidebar-link" onClick={signOut}>
            <LogOut size={15} /> Sign out
          </button>
        </div>
      </aside>

      <main className="chat-main">
        <header className="topbar">
          <button
            type="button"
            className="icon-button mobile-menu"
            onClick={() => setSidebarOpen(true)}
            aria-label="Open menu"
          >
            <Menu size={18} />
          </button>
          <div className="topbar-title">
            <h1>{currentTitle}</h1>
            <span className="topbar-sub">
              <Sparkles size={12} /> Multi-agent knowledge assistant
            </span>
          </div>
          <button
            type="button"
            className="icon-button mobile-new"
            onClick={startNewConversation}
            aria-label="New conversation"
          >
            <Plus size={18} />
          </button>
        </header>

        <div className="messages">
          <div className="messages-inner">
            {bootError && (
              <Alert variant="error" onClose={() => setBootError("")}>
                {bootError}
              </Alert>
            )}

            {loadingConversation && (
              <div className="chat-loading">
                <span className="spinner dark" /> Loading conversation…
              </div>
            )}

            {!loadingConversation && messages.length === 0 && (
              <Welcome departments={departments} onPick={(text) => void sendMessage(text)} />
            )}

            {!loadingConversation &&
              messages.map((message, index) => (
                <MessageBubble
                  key={`${message.role}-${index}`}
                  message={message}
                  userName={user?.full_name ?? "You"}
                />
              ))}

            {sending && (
              <div className="msg assistant">
                <div className="msg-avatar assistant" aria-hidden="true">
                  <Sparkles size={16} />
                </div>
                <div className="bubble assistant-bubble typing-bubble">
                  <span className="typing-dots" aria-hidden="true">
                    <span />
                    <span />
                    <span />
                  </span>
                  <span>Consulting department agents…</span>
                </div>
              </div>
            )}

            <div ref={bottomRef} />
          </div>
        </div>

        <div className="composer-wrap">
          {error && (
            <div className="composer-alerts">
              <Alert variant="error" onClose={() => setError("")}>
                {error}
              </Alert>
            </div>
          )}
          <form
            className="composer"
            onSubmit={(event) => {
              event.preventDefault();
              void sendMessage();
            }}
          >
            <textarea
              ref={textareaRef}
              rows={1}
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask anything across HR, Finance, Legal, IT…"
              disabled={sending}
              aria-label="Message"
            />
            <button
              type="submit"
              className="send-button"
              disabled={!input.trim() || sending}
              aria-label="Send message"
            >
              <Send size={18} />
            </button>
          </form>
          <p className="composer-hint">
            Enter to send · Shift+Enter for a new line · Results respect your document access
            level
          </p>
        </div>
      </main>
    </div>
  );
}

function Welcome({
  departments,
  onPick
}: {
  departments: Department[];
  onPick: (text: string) => void;
}) {
  return (
    <div className="welcome">
      <div className="welcome-mark">
        <BrandMark />
      </div>
      <span className="welcome-kicker">Your organization's knowledge, connected</span>
      <h2>Ask across every department</h2>
      <p className="welcome-copy">
        One question can span HR policies, finance procedures, legal guidance, and IT
        runbooks. Agents pick the right knowledge bases and return a cited markdown answer.
      </p>

      {departments.length > 0 && (
        <div className="dept-chips">
          {departments.map((department) => (
            <span className="dept-chip" key={department.id}>
              <Database size={12} />
              {department.name}
              <small>{backendLabel(department.backend)}</small>
            </span>
          ))}
        </div>
      )}

      <div className="suggestions">
        {SUGGESTIONS.map((suggestion) => (
          <button
            type="button"
            className="suggestion"
            key={suggestion.title}
            onClick={() => onPick(suggestion.title)}
          >
            <span>{suggestion.title}</span>
            <small>{suggestion.hint}</small>
          </button>
        ))}
      </div>
    </div>
  );
}
