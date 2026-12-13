import { useState } from "react";
import { Bot, Check, Copy, Download, User, TriangleAlert } from "lucide-react";

import type { ChatMessage } from "../types";
import { buildAnswerMarkdown, downloadMarkdown, initials } from "../utils";
import { MarkdownMessage } from "./MarkdownMessage";
import { SourceList } from "./SourceList";

export function MessageBubble({
  message,
  userName
}: {
  message: ChatMessage;
  userName: string;
}) {
  const [copied, setCopied] = useState(false);

  async function copyAnswer() {
    try {
      await navigator.clipboard.writeText(message.content);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  }

  function download() {
    const markdown = buildAnswerMarkdown(message.content, message.sources);
    downloadMarkdown(`orgrag-answer-${new Date().toISOString().slice(0, 10)}.md`, markdown);
  }

  if (message.role === "user") {
    return (
      <div className="msg user">
        <div className="msg-avatar user" title={userName}>
          {initials(userName)}
        </div>
        <div className="bubble user-bubble">{message.content}</div>
      </div>
    );
  }

  return (
    <div className="msg assistant">
      <div className="msg-avatar assistant" aria-hidden="true">
        <Bot size={17} />
      </div>
      <div className="bubble assistant-bubble">
        <MarkdownMessage content={message.content} />

        {message.warnings && message.warnings.length > 0 && (
          <div className="inline-warning">
            <TriangleAlert size={15} aria-hidden="true" />
            <div>
              <strong>Heads up</strong>
              <ul>
                {message.warnings.map((warning) => (
                  <li key={warning}>{warning}</li>
                ))}
              </ul>
            </div>
          </div>
        )}

        {message.sources && message.sources.length > 0 && (
          <SourceList sources={message.sources} />
        )}

        <div className="answer-footer">
          <div className="agents-row">
            {message.agents_used && message.agents_used.length > 0 ? (
              <>
                <span className="agents-label">Agents consulted</span>
                {message.agents_used.map((agent) => (
                  <span className="agent-chip" key={agent}>
                    {agent}
                  </span>
                ))}
              </>
            ) : (
              <span className="agents-label">Answered directly</span>
            )}
          </div>
          <div className="answer-actions">
            <button type="button" className="icon-button" onClick={copyAnswer}>
              {copied ? <Check size={15} /> : <Copy size={15} />}
              <span>{copied ? "Copied" : "Copy"}</span>
            </button>
            <button type="button" className="icon-button" onClick={download}>
              <Download size={15} />
              <span>Save .md</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
