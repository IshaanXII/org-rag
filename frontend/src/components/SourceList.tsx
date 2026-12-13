import { FileText } from "lucide-react";

import type { Source } from "../types";
import { VisibilityBadge } from "./VisibilityBadge";

export function SourceList({ sources }: { sources: Source[] }) {
  if (!sources.length) return null;

  return (
    <details className="sources">
      <summary>
        <span>Sources</span>
        <span className="source-count">{sources.length}</span>
      </summary>
      <div className="source-list">
        {sources.map((source) => (
          <article className="source-card" key={`${source.chunk_id}-${source.n}`}>
            <div className="source-head">
              <span className="source-index">[{source.n}]</span>
              <FileText size={14} aria-hidden="true" />
              <span className="source-file">{source.filename}</span>
              <VisibilityBadge visibility={source.visibility} />
              <span className="source-score">{Math.round(source.score * 100)}% match</span>
            </div>
            <div className="source-meta">
              {source.department} · chunk {source.chunk_index + 1}
            </div>
            <p className="source-snippet">{source.snippet}</p>
          </article>
        ))}
      </div>
    </details>
  );
}
