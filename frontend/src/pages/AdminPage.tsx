import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import {
  ArrowLeft,
  Building2,
  Database,
  FileText,
  Power,
  RefreshCw,
  ShieldCheck,
  Trash2,
  UploadCloud,
  UserPlus,
  Users as UsersIcon
} from "lucide-react";

import { api } from "../api";
import { useAuth } from "../auth";
import { Alert } from "../components/Alert";
import { BrandMark } from "../components/BrandMark";
import { VisibilityBadge } from "../components/VisibilityBadge";
import {
  backendLabel,
  errorMessage,
  formatBytes,
  formatDate,
  initials
} from "../utils";
import type {
  Department,
  DocumentInfo,
  User,
  VectorBackend,
  Visibility
} from "../types";

type Tab = "documents" | "departments" | "users";

const VISIBILITY_HELP: Record<Visibility, string> = {
  public: "Anyone signed in can retrieve this document.",
  internal: "All signed-in company employees can retrieve it.",
  department: "Only members of this department (and admins) can retrieve it."
};

export function AdminPage() {
  const { user } = useAuth();
  const [tab, setTab] = useState<Tab>("documents");
  const [departments, setDepartments] = useState<Department[]>([]);
  const [users, setUsers] = useState<User[]>([]);
  const [documents, setDocuments] = useState<DocumentInfo[]>([]);
  const [selectedDept, setSelectedDept] = useState<number | "">("");
  const [file, setFile] = useState<File | null>(null);
  const [visibility, setVisibility] = useState<Visibility>("internal");
  const [busy, setBusy] = useState(false);
  const [loadingDocs, setLoadingDocs] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [deptName, setDeptName] = useState("");
  const [deptDescription, setDeptDescription] = useState("");
  const [deptBackend, setDeptBackend] = useState<VectorBackend>("chroma");

  const [userName, setUserName] = useState("");
  const [userEmail, setUserEmail] = useState("");
  const [userPassword, setUserPassword] = useState("");
  const [userRole, setUserRole] = useState<"employee" | "admin">("employee");
  const [userDepartments, setUserDepartments] = useState<number[]>([]);

  const fileInputRef = useRef<HTMLInputElement>(null);

  const loadBase = useCallback(async () => {
    const [departmentList, userList] = await Promise.all([
      api.departments(),
      api.users()
    ]);
    setDepartments(departmentList);
    setUsers(userList);
    setSelectedDept((current) => {
      if (!departmentList.length) return "";
      if (current !== "" && departmentList.some((item) => item.id === current)) {
        return current;
      }
      return departmentList[0].id;
    });
  }, []);

  useEffect(() => {
    loadBase().catch((err) => setError(errorMessage(err)));
  }, [loadBase]);

  useEffect(() => {
    if (selectedDept === "") {
      setDocuments([]);
      return;
    }
    let active = true;
    setLoadingDocs(true);
    api
      .documents(Number(selectedDept))
      .then((list) => {
        if (active) setDocuments(list);
      })
      .catch((err) => {
        if (active) setError(errorMessage(err));
      })
      .finally(() => {
        if (active) setLoadingDocs(false);
      });
    return () => {
      active = false;
    };
  }, [selectedDept, reloadKey]);

  const totalDocuments = departments.reduce(
    (total, department) => total + department.document_count,
    0
  );

  async function handleUpload(event: FormEvent) {
    event.preventDefault();
    if (!file || selectedDept === "" || busy) return;
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      const document = await api.uploadDocument(Number(selectedDept), file, visibility);
      setSuccess(
        `Indexed "${document.filename}" into ${document.chunk_count} vector chunks.`
      );
      setFile(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
      setReloadKey((key) => key + 1);
      const departmentList = await api.departments();
      setDepartments(departmentList);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function handleDeleteDocument(document: DocumentInfo) {
    if (!window.confirm(`Delete "${document.filename}" and its vectors?`)) return;
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      await api.deleteDocument(document.id);
      setSuccess(`Deleted "${document.filename}".`);
      setReloadKey((key) => key + 1);
      const departmentList = await api.departments();
      setDepartments(departmentList);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function handleCreateDepartment(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      const created = await api.createDepartment({
        name: deptName.trim(),
        description: deptDescription.trim(),
        backend: deptBackend
      });
      setSuccess(`Created "${created.name}" on ${backendLabel(created.backend)}.`);
      setDeptName("");
      setDeptDescription("");
      setDeptBackend("chroma");
      setSelectedDept(created.id);
      await loadBase();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function handleDeleteDepartment(department: Department) {
    if (
      !window.confirm(
        `Delete "${department.name}" and all ${department.document_count} indexed document(s)? This cannot be undone.`
      )
    ) {
      return;
    }
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      await api.deleteDepartment(department.id);
      setSuccess(`Deleted department "${department.name}".`);
      await loadBase();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function handleCreateUser(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      const created = await api.createUser({
        email: userEmail.trim(),
        full_name: userName.trim(),
        password: userPassword,
        role: userRole,
        department_ids: userDepartments
      });
      setSuccess(`Created account for ${created.full_name}.`);
      setUserName("");
      setUserEmail("");
      setUserPassword("");
      setUserRole("employee");
      setUserDepartments([]);
      const userList = await api.users();
      setUsers(userList);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function toggleUserActive(target: User) {
    if (target.id === user?.id) return;
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      await api.updateUser(target.id, { is_active: !target.is_active });
      setSuccess(
        `${target.full_name} ${target.is_active ? "deactivated" : "reactivated"}.`
      );
      setUsers(await api.users());
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  function toggleUserDepartment(id: number) {
    setUserDepartments((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id]
    );
  }

  return (
    <div className="admin-page">
      <div className="admin-shell">
        <header className="admin-topbar">
          <div className="admin-brand">
            <BrandMark small />
            <div>
              <span className="admin-kicker">OrgRAG</span>
              <h1>Admin console</h1>
            </div>
          </div>
          <div className="admin-topbar-actions">
            <span className="admin-user">{user?.full_name}</span>
            <Link to="/" className="btn ghost">
              <ArrowLeft size={15} /> Back to chat
            </Link>
          </div>
        </header>

        <div className="stat-grid">
          <div className="stat-card">
            <span className="stat-icon indigo">
              <Building2 size={19} />
            </span>
            <div>
              <strong>{departments.length}</strong>
              <span>Departments</span>
            </div>
          </div>
          <div className="stat-card">
            <span className="stat-icon violet">
              <FileText size={19} />
            </span>
            <div>
              <strong>{totalDocuments}</strong>
              <span>Indexed documents</span>
            </div>
          </div>
          <div className="stat-card">
            <span className="stat-icon emerald">
              <UsersIcon size={19} />
            </span>
            <div>
              <strong>{users.length}</strong>
              <span>User accounts</span>
            </div>
          </div>
        </div>

        <div className="tabs-row">
          <div className="tabs" role="tablist" aria-label="Admin sections">
            <button
              type="button"
              className={`tab${tab === "documents" ? " active" : ""}`}
              onClick={() => setTab("documents")}
            >
              <FileText size={15} /> Documents
            </button>
            <button
              type="button"
              className={`tab${tab === "departments" ? " active" : ""}`}
              onClick={() => setTab("departments")}
            >
              <Building2 size={15} /> Departments
            </button>
            <button
              type="button"
              className={`tab${tab === "users" ? " active" : ""}`}
              onClick={() => setTab("users")}
            >
              <UsersIcon size={15} /> Users
            </button>
          </div>
          <button
            type="button"
            className="btn ghost small"
            onClick={() => loadBase().catch((err) => setError(errorMessage(err)))}
          >
            <RefreshCw size={14} /> Refresh
          </button>
        </div>

        <div className="admin-alerts">
          {error && (
            <Alert variant="error" onClose={() => setError("")}>
              {error}
            </Alert>
          )}
          {success && (
            <Alert variant="success" onClose={() => setSuccess("")}>
              {success}
            </Alert>
          )}
        </div>

        {tab === "documents" && (
          <div className="admin-stack">
            <section className="panel">
              <div className="panel-head">
                <div>
                  <h2>Index a document</h2>
                  <p>
                    Upload a file, choose its access level, and the system chunks, embeds,
                    and stores it in the department's vector database.
                  </p>
                </div>
              </div>

              {departments.length === 0 ? (
                <div className="empty-state">
                  <Building2 size={24} />
                  <p>Create a department first, then upload documents to it.</p>
                  <button
                    type="button"
                    className="btn primary small"
                    onClick={() => setTab("departments")}
                  >
                    Go to departments
                  </button>
                </div>
              ) : (
                <form onSubmit={handleUpload} className="upload-form">
                  <div className="form-grid cols-3">
                    <label className="field">
                      <span>Department</span>
                      <select
                        value={selectedDept}
                        onChange={(event) =>
                          setSelectedDept(
                            event.target.value === "" ? "" : Number(event.target.value)
                          )
                        }
                      >
                        {departments.map((department) => (
                          <option key={department.id} value={department.id}>
                            {department.name} · {backendLabel(department.backend)}
                          </option>
                        ))}
                      </select>
                    </label>

                    <label className="field">
                      <span>Visibility</span>
                      <select
                        value={visibility}
                        onChange={(event) =>
                          setVisibility(event.target.value as Visibility)
                        }
                      >
                        <option value="internal">Company (all employees)</option>
                        <option value="public">Public (all signed-in users)</option>
                        <option value="department">Department members only</option>
                      </select>
                    </label>

                    <div className="field">
                      <span>Access note</span>
                      <div className="field-note">{VISIBILITY_HELP[visibility]}</div>
                    </div>
                  </div>

                  <label className="file-drop">
                    <UploadCloud size={22} />
                    <span>{file ? file.name : "Choose a PDF, DOCX, TXT, or MD file"}</span>
                    <small>Maximum size is configured by the server (default 25 MB).</small>
                    <input
                      ref={fileInputRef}
                      type="file"
                      accept=".pdf,.docx,.txt,.md"
                      onChange={(event) => setFile(event.target.files?.[0] ?? null)}
                      hidden
                    />
                  </label>

                  <div className="form-actions">
                    <p className="hint">
                      Uploads are indexed synchronously. Large documents may take a few
                      seconds while embeddings are generated.
                    </p>
                    <button
                      type="submit"
                      className="btn primary"
                      disabled={!file || busy || selectedDept === ""}
                    >
                      {busy ? (
                        <>
                          <span className="spinner" /> Indexing…
                        </>
                      ) : (
                        <>
                          <UploadCloud size={16} /> Upload &amp; index
                        </>
                      )}
                    </button>
                  </div>
                </form>
              )}
            </section>

            <section className="panel">
              <div className="panel-head row">
                <div>
                  <h2>Indexed documents</h2>
                  <p>
                    {departments.find((department) => department.id === selectedDept)?.name ??
                      "No department selected"}
                  </p>
                </div>
                <button
                  type="button"
                  className="btn ghost small"
                  onClick={() => setReloadKey((key) => key + 1)}
                  disabled={selectedDept === ""}
                >
                  <RefreshCw size={14} /> Reload
                </button>
              </div>

              {loadingDocs ? (
                <div className="table-loading">
                  <span className="spinner dark" /> Loading documents…
                </div>
              ) : documents.length === 0 ? (
                <div className="empty-state">
                  <FileText size={24} />
                  <p>No documents are indexed for this department yet.</p>
                </div>
              ) : (
                <div className="table-wrap">
                  <table className="admin-table">
                    <thead>
                      <tr>
                        <th>Document</th>
                        <th>Visibility</th>
                        <th>Chunks</th>
                        <th>Size</th>
                        <th>Uploaded</th>
                        <th aria-label="Actions" />
                      </tr>
                    </thead>
                    <tbody>
                      {documents.map((document) => (
                        <tr key={document.id}>
                          <td>
                            <div className="doc-name">
                              <FileText size={15} />
                              <span>{document.filename}</span>
                            </div>
                          </td>
                          <td>
                            <VisibilityBadge visibility={document.visibility} />
                          </td>
                          <td>{document.chunk_count}</td>
                          <td>{formatBytes(document.size_bytes)}</td>
                          <td className="muted">{formatDate(document.created_at)}</td>
                          <td className="align-right">
                            <button
                              type="button"
                              className="btn danger icon-only small"
                              onClick={() => void handleDeleteDocument(document)}
                              disabled={busy}
                              aria-label={`Delete ${document.filename}`}
                            >
                              <Trash2 size={14} />
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </div>
        )}

        {tab === "departments" && (
          <div className="admin-two-col">
            <section className="panel">
              <div className="panel-head">
                <div>
                  <h2>Add a department</h2>
                  <p>
                    Each department gets an isolated collection in its assigned vector
                    database. Diversifying backends reduces single-vendor failure risk.
                  </p>
                </div>
              </div>
              <form onSubmit={handleCreateDepartment} className="stack-form">
                <label className="field">
                  <span>Name</span>
                  <input
                    value={deptName}
                    onChange={(event) => setDeptName(event.target.value)}
                    placeholder="e.g. Research & Development"
                    required
                    minLength={2}
                  />
                </label>
                <label className="field">
                  <span>Description</span>
                  <textarea
                    value={deptDescription}
                    onChange={(event) => setDeptDescription(event.target.value)}
                    placeholder="What knowledge does this department own? Agents use this to route questions."
                    rows={3}
                  />
                </label>
                <label className="field">
                  <span>Vector database</span>
                  <select
                    value={deptBackend}
                    onChange={(event) =>
                      setDeptBackend(event.target.value as VectorBackend)
                    }
                  >
                    <option value="chroma">ChromaDB · embedded</option>
                    <option value="qdrant">Qdrant · Docker service</option>
                    <option value="pgvector">PostgreSQL + pgvector · Docker service</option>
                  </select>
                </label>
                <p className="field-note">
                  ChromaDB runs inside the application container. Qdrant and pgvector are
                  provided by Docker Compose.
                </p>
                <button
                  type="submit"
                  className="btn primary"
                  disabled={busy || deptName.trim().length < 2}
                >
                  <Building2 size={16} /> Create department
                </button>
              </form>
            </section>

            <section className="panel">
              <div className="panel-head row">
                <div>
                  <h2>Departments</h2>
                  <p>Knowledge ownership and vector backend assignments.</p>
                </div>
              </div>
              <div className="department-grid">
                {departments.map((department) => (
                  <article className="department-card" key={department.id}>
                    <div className="department-card-head">
                      <span className="dept-icon">
                        <Building2 size={16} />
                      </span>
                      <div className="department-title">
                        <h3>{department.name}</h3>
                        <span className="slug">/{department.slug}</span>
                      </div>
                      <button
                        type="button"
                        className="btn danger icon-only small"
                        onClick={() => void handleDeleteDepartment(department)}
                        disabled={busy}
                        aria-label={`Delete ${department.name}`}
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                    <p className="department-desc">
                      {department.description || "No description yet."}
                    </p>
                    <div className="department-meta">
                      <span className={`backend-badge ${department.backend}`}>
                        <Database size={12} /> {backendLabel(department.backend)}
                      </span>
                      <span className="muted">{department.document_count} documents</span>
                    </div>
                  </article>
                ))}
                {departments.length === 0 && (
                  <div className="empty-state">
                    <Building2 size={24} />
                    <p>No departments configured.</p>
                  </div>
                )}
              </div>
            </section>
          </div>
        )}

        {tab === "users" && (
          <div className="admin-stack">
            <section className="panel">
              <div className="panel-head">
                <div>
                  <h2>Create a user</h2>
                  <p>
                    Department membership unlocks department-only documents. Company-level
                    documents are available to every active employee.
                  </p>
                </div>
              </div>
              <form onSubmit={handleCreateUser} className="stack-form">
                <div className="form-grid cols-3">
                  <label className="field">
                    <span>Full name</span>
                    <input
                      value={userName}
                      onChange={(event) => setUserName(event.target.value)}
                      placeholder="Jordan Doe"
                      required
                      minLength={2}
                    />
                  </label>
                  <label className="field">
                    <span>Email</span>
                    <input
                      type="email"
                      value={userEmail}
                      onChange={(event) => setUserEmail(event.target.value)}
                      placeholder="jordan@company.com"
                      required
                    />
                  </label>
                  <label className="field">
                    <span>Password</span>
                    <input
                      type="password"
                      value={userPassword}
                      onChange={(event) => setUserPassword(event.target.value)}
                      placeholder="At least 8 characters"
                      required
                      minLength={8}
                      autoComplete="new-password"
                    />
                  </label>
                </div>

                <div className="form-grid cols-2">
                  <label className="field">
                    <span>Role</span>
                    <select
                      value={userRole}
                      onChange={(event) =>
                        setUserRole(event.target.value as "employee" | "admin")
                      }
                    >
                      <option value="employee">Employee</option>
                      <option value="admin">Administrator</option>
                    </select>
                  </label>
                  <div className="field">
                    <span>Department membership</span>
                    <div className="checkbox-grid">
                      {departments.map((department) => (
                        <label className="checkbox" key={department.id}>
                          <input
                            type="checkbox"
                            checked={userDepartments.includes(department.id)}
                            onChange={() => toggleUserDepartment(department.id)}
                          />
                          <span>{department.name}</span>
                        </label>
                      ))}
                      {departments.length === 0 && (
                        <span className="muted">No departments available.</span>
                      )}
                    </div>
                  </div>
                </div>

                <div className="form-actions">
                  <p className="hint">
                    Administrators can manage all knowledge bases regardless of membership.
                  </p>
                  <button
                    type="submit"
                    className="btn primary"
                    disabled={
                      busy ||
                      !userName.trim() ||
                      !userEmail.trim() ||
                      userPassword.length < 8
                    }
                  >
                    <UserPlus size={16} /> Create user
                  </button>
                </div>
              </form>
            </section>

            <section className="panel">
              <div className="panel-head">
                <div>
                  <h2>Users</h2>
                  <p>Account roles, department access, and activation status.</p>
                </div>
              </div>

              <div className="user-list">
                {users.map((account) => (
                  <article className="user-row" key={account.id}>
                    <div className="user-identity">
                      <div className="user-avatar">{initials(account.full_name)}</div>
                      <div>
                        <strong>
                          {account.full_name}
                          {account.id === user?.id && <span className="you-badge">You</span>}
                        </strong>
                        <span>{account.email}</span>
                      </div>
                    </div>
                    <div className="user-cell">
                      <span className={`role-badge ${account.role}`}>
                        {account.role === "admin" ? (
                          <>
                            <ShieldCheck size={12} /> Administrator
                          </>
                        ) : (
                          "Employee"
                        )}
                      </span>
                    </div>
                    <div className="user-cell departments-cell">
                      {account.departments.length > 0 ? (
                        account.departments.map((department) => (
                          <span className="mini-chip" key={department.id}>
                            {department.name}
                          </span>
                        ))
                      ) : (
                        <span className="muted">Company-wide only</span>
                      )}
                    </div>
                    <div className="user-cell status-cell">
                      <span className={`status-dot ${account.is_active ? "on" : "off"}`} />
                      {account.is_active ? "Active" : "Inactive"}
                    </div>
                    <button
                      type="button"
                      className="btn ghost small"
                      onClick={() => void toggleUserActive(account)}
                      disabled={busy || account.id === user?.id}
                      title={
                        account.id === user?.id
                          ? "You cannot deactivate your own account"
                          : undefined
                      }
                    >
                      <Power size={14} /> {account.is_active ? "Deactivate" : "Activate"}
                    </button>
                  </article>
                ))}
                {users.length === 0 && (
                  <div className="empty-state">
                    <UsersIcon size={24} />
                    <p>No users found.</p>
                  </div>
                )}
              </div>
            </section>
          </div>
        )}
      </div>
    </div>
  );
}
