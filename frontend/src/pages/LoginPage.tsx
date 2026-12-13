import { useState, type FormEvent } from "react";
import { Navigate } from "react-router-dom";
import {
  ArrowRight,
  Bot,
  Database,
  Eye,
  EyeOff,
  FileDown,
  ShieldCheck,
  Smartphone
} from "lucide-react";

import { useAuth } from "../auth";
import { Alert } from "../components/Alert";
import { BrandMark } from "../components/BrandMark";
import { errorMessage } from "../utils";

export function LoginPage() {
  const { user, signIn } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  if (user) return <Navigate to="/" replace />;

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (submitting) return;
    setError("");
    setSubmitting(true);
    try {
      await signIn(email.trim(), password);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="login-page">
      <section className="login-hero">
        <div className="hero-brand">
          <BrandMark />
          <div>
            <div className="brand-name">OrgRAG</div>
            <div className="brand-sub">Organization Knowledge Hub</div>
          </div>
        </div>

        <div className="hero-copy">
          <span className="hero-kicker">Multi-agent · Access-aware · Mobile-ready</span>
          <h2>One conversation across every department.</h2>
          <p>
            Ask in plain language. Specialist agents route your question to the right
            department knowledge bases, respect document access levels, and return cited
            answers in markdown.
          </p>

          <ul className="hero-features">
            <li>
              <ShieldCheck size={19} />
              <div>
                <strong>Document-level RBAC</strong>
                <span>Public, company-wide, and department-only knowledge stays separated.</span>
              </div>
            </li>
            <li>
              <Bot size={19} />
              <div>
                <strong>Multi-agent routing</strong>
                <span>An orchestrator consults the relevant expert agents and synthesizes one answer.</span>
              </div>
            </li>
            <li>
              <Database size={19} />
              <div>
                <strong>Polyglot vector stores</strong>
                <span>Department knowledge is isolated on ChromaDB, Qdrant, or PostgreSQL/pgvector.</span>
              </div>
            </li>
            <li>
              <Smartphone size={19} />
              <div>
                <strong>Installable everywhere</strong>
                <span>Use it in the browser or install the PWA on Android and iOS.</span>
              </div>
            </li>
            <li>
              <FileDown size={19} />
              <div>
                <strong>Markdown output</strong>
                <span>Copy answers or save them as .md files with sources attached.</span>
              </div>
            </li>
          </ul>
        </div>

        <p className="hero-footnote">
          Access is governed by department membership and document visibility. Answers are
          generated from indexed company documents only.
        </p>
      </section>

      <section className="login-panel">
        <div className="login-card">
          <div className="login-mobile-brand">
            <BrandMark />
            <span>OrgRAG</span>
          </div>
          <h1>Welcome back</h1>
          <p className="login-sub">
            Sign in with your organization account to query the knowledge hub.
          </p>

          {error && (
            <Alert variant="error" onClose={() => setError("")}>
              {error}
            </Alert>
          )}

          <form onSubmit={handleSubmit} className="login-form">
            <label className="field">
              <span>Work email</span>
              <input
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                placeholder="you@company.com"
                autoComplete="email"
                required
                autoFocus
              />
            </label>

            <label className="field">
              <span>Password</span>
              <div className="password-wrap">
                <input
                  type={showPassword ? "text" : "password"}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  placeholder="Enter your password"
                  autoComplete="current-password"
                  required
                />
                <button
                  type="button"
                  className="password-toggle"
                  onClick={() => setShowPassword((value) => !value)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                >
                  {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                </button>
              </div>
            </label>

            <button type="submit" className="btn primary login-submit" disabled={submitting}>
              {submitting ? (
                <>
                  <span className="spinner" /> Signing in…
                </>
              ) : (
                <>
                  Sign in <ArrowRight size={17} />
                </>
              )}
            </button>
          </form>

          <p className="login-hint">
            Use the credentials supplied by your administrator. The seeded admin account is
            documented in the project README.
          </p>
        </div>
      </section>
    </div>
  );
}
