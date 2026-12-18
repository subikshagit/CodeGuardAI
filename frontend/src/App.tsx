import { downloadReviewReport } from "./reviewReport";
import type { ComplexityAnalysis, SavedReview } from "./reviewReport";

import { useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import Editor from "@monaco-editor/react";
import {
  ShieldCheck, Code2, History, Activity, Play, UploadCloud, Gauge,
  Loader2, AlertTriangle, Sparkles, FileCode2, CheckCircle2,
  Terminal, LogIn, UserPlus, LogOut, Users, ArrowRight, Copy
} from "lucide-react";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
const TOKEN_KEY = "codeguard_access_token";

type User = {
  id: number;
  name: string;
  email: string;
  role: "admin" | "user";
};

// Normalize user data from backend responses.
// Supports both {id, name, email, role} and {user: {...}}.
function normalizeUser(raw: any): User {
  const source = raw?.user ?? raw ?? {};
  const email = String(source.email || "");
  const name = String(
    source.name ||
    source.full_name ||
    email.split("@")[0] ||
    "User"
  );

  return {
    id: Number(source.id || 0),
    name,
    email,
    role: source.role === "admin" ? "admin" : "user"
  };
}

function getUserInitial(user?: User | null): string {
  const name = user?.name?.trim();
  const email = user?.email?.trim();

  return (name?.charAt(0) || email?.charAt(0) || "U").toUpperCase();
}

const samples: Record<string, string> = {
  python: `import sqlite3

API_KEY = "sk_test_123456789"

def get_user(user_id):
    query = "SELECT * FROM users WHERE id = " + user_id
    conn = sqlite3.connect("app.db")
    cursor = conn.cursor()
    cursor.execute(query)
    try:
        return cursor.fetchone()
    except:
        return None

def calculate_total(items):
    total = 0
    for item in items:
        total = total + item
    return total
`,
  javascript: `const API_KEY = "demo_secret_123456";
function findUser(input) {
  return eval(input);
}`,
  typescript: `const password: string = "demo_password_123";
function greet(name: any) {
  return "Hello " + name;
}`,
  java: `public class Demo {
  public static void main(String[] args) {
    System.out.println("Hello CodeGuard");
  }
}`
};

function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

async function apiRequest(path: string, options: RequestInit = {}) {
  const token = getToken();

  return fetch(API + path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers
    }
  });
}

function App() {
  const [page, setPage] = useState("home");
  const [user, setUser] = useState<User | null>(null);
  const [authLoading, setAuthLoading] = useState(true);

  useEffect(() => {
    async function checkSession() {
      const token = getToken();

      if (!token) {
        setAuthLoading(false);
        return;
      }

      try {
        const response = await apiRequest("/api/auth/me");

        if (!response.ok) {
          localStorage.removeItem(TOKEN_KEY);
          setUser(null);
        } else {
          const data = await response.json();
          const sessionUser = normalizeUser(data);

          setUser(sessionUser);
          setPage(
            sessionUser.role === "admin" ? "admin" : "dashboard"
          );
        }
      } catch {
        setUser(null);
      } finally {
        setAuthLoading(false);
      }
    }

    checkSession();
  }, []);

  function logout() {
    localStorage.removeItem(TOKEN_KEY);
    setUser(null);
    setPage("home");
  }

  if (authLoading) {
    return (
      <div className="auth-screen">
        <Loader2 className="spin" />
        <p>Checking your session...</p>
      </div>
    );
  }

  if (page === "login" || page === "register") {
    return (
      <AuthPage
        mode={page}
        onNavigate={setPage}
        onSuccess={(loggedInUser) => {
          const normalized = normalizeUser(loggedInUser);

          setUser(normalized);
          setPage(
            normalized.role === "admin" ? "admin" : "dashboard"
          );
        }}
      />
    );
  }

  if (!user) {
    return <LandingPage onNavigate={setPage} />;
  }

  if (page === "admin") {
    if (user.role !== "admin") {
      setPage("dashboard");
      return null;
    }

    return (
      <AdminPage
        user={user}
        onLogout={logout}
        onDashboard={() => setPage("dashboard")}
      />
    );
  }

  if (page === "dashboard") {
    return (
      <Dashboard
        user={user}
        onLogout={logout}
        onAdmin={() => setPage("admin")}
      />
    );
  }

  return <LandingPage onNavigate={setPage} />;
}

function LandingPage({
  onNavigate
}: {
  onNavigate: (page: string) => void;
}) {
  return (
    <div className="landing-page">
      <nav className="landing-nav">
        <div className="brand">
          <div className="logo"><ShieldCheck /></div>
          <div>
            <b>CodeGuard AI</b>
            <small>CODE INTELLIGENCE</small>
          </div>
        </div>

        <div className="landing-links">
          <button onClick={() => onNavigate("login")}>Login</button>
          <button
            className="primary-btn"
            onClick={() => onNavigate("register")}
          >
            Get started <ArrowRight size={16} />
          </button>
        </div>
      </nav>

      <section className="landing-hero">
        <div className="hero-badge">
          <Sparkles size={14} /> AI-POWERED CODE INTELLIGENCE
        </div>

        <h1>
          Write better code.
          <br />
          <span>Ship with confidence.</span>
        </h1>

        <p>
          Analyze code, detect security vulnerabilities, identify bugs,
          and improve code quality using static analysis and AI.
        </p>

        <div className="hero-actions">
          <button
            className="primary-btn"
            onClick={() => onNavigate("register")}
          >
            Create free account <ArrowRight size={17} />
          </button>
          <button
            className="secondary-btn"
            onClick={() => onNavigate("login")}
          >
            Sign in
          </button>
        </div>

        <div className="hero-features">
          <span><CheckCircle2 /> Static analysis</span>
          <span><CheckCircle2 /> Security scanning</span>
          <span><CheckCircle2 /> AI code review</span>
        </div>
      </section>

      <section className="landing-preview">
        <div className="preview-top">
          <span><Code2 size={16} /> CodeGuard workspace</span>
          <span className="preview-status">● SYSTEM READY</span>
        </div>

        <div className="preview-content">
          <div className="preview-editor">
            <div className="preview-line">01&nbsp; def authenticate(user):</div>
            <div className="preview-line">02&nbsp; &nbsp; &nbsp; password = user.password</div>
            <div className="preview-line">03&nbsp; &nbsp; &nbsp; return verify(password)</div>
            <div className="preview-line">&nbsp;</div>
            <div className="preview-line">04&nbsp; # Security analysis enabled</div>
          </div>

          <div className="preview-results">
            <b><ShieldCheck size={17} /> Analysis overview</b>
            <div><span>Code quality</span><strong>92/100</strong></div>
            <div><span>Security checks</span><strong>Active</strong></div>
            <div><span>AI analysis</span><strong>Ready</strong></div>
          </div>
        </div>
      </section>

      <footer className="landing-footer">
        CodeGuard AI · Intelligent code analysis
      </footer>
    </div>
  );
}

function AuthPage({
  mode,
  onNavigate,
  onSuccess
}: {
  mode: string;
  onNavigate: (page: string) => void;
  onSuccess: (user: User) => void;
}) {
  const isRegister = mode === "register";

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function submit(e: FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError("");

    try {
      const response = await fetch(
        API + (isRegister ? "/api/auth/register" : "/api/auth/login"),
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(
            isRegister
              ? { name, email, password }
              : { email, password }
          )
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Authentication failed. Please check your details."
        );
      }

      if (isRegister) {
        onNavigate("login");
        return;
      }

      if (!data.access_token) {
        throw new Error("Login response did not contain an access token.");
      }

      localStorage.setItem(TOKEN_KEY, data.access_token);

      onSuccess(normalizeUser(data.user ?? data));
    } catch (err: any) {
      setError(err.message || "Unable to connect to the server.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="auth-screen">
      <div className="auth-card">
        <button
          className="auth-brand"
          onClick={() => onNavigate("home")}
        >
          <div className="logo"><ShieldCheck /></div>
          <div>
            <b>CodeGuard AI</b>
            <small>CODE INTELLIGENCE</small>
          </div>
        </button>

        <div className="auth-heading">
          <h1>{isRegister ? "Create your account" : "Welcome back"}</h1>
          <p>
            {isRegister
              ? "Start analyzing your code with intelligent AI tools."
              : "Sign in to continue to your workspace."}
          </p>
        </div>

        <form onSubmit={submit} className="auth-form">
          {isRegister && (
            <label>
              Full name
              <input
                value={name}
                onChange={e => setName(e.target.value)}
                placeholder="Enter your name"
                minLength={2}
                maxLength={100}
                required
              />
            </label>
          )}

          <label>
            Email address
            <input
              type="email"
              value={email}
              onChange={e => setEmail(e.target.value)}
              placeholder="you@example.com"
              required
            />
          </label>

          <label>
            Password
            <input
              type="password"
              value={password}
              onChange={e => setPassword(e.target.value)}
              placeholder={
                isRegister ? "Minimum 8 characters" : "Enter password"
              }
              minLength={isRegister ? 8 : undefined}
              maxLength={128}
              required
            />
          </label>

          {error && (
            <div className="error">
              <AlertTriangle /> {error}
            </div>
          )}

          <button className="primary-btn auth-submit" disabled={loading}>
            {loading
              ? <><Loader2 className="spin" /> Please wait...</>
              : isRegister
                ? <><UserPlus size={17} /> Create account</>
                : <><LogIn size={17} /> Sign in</>}
          </button>
        </form>

        <div className="auth-switch">
          {isRegister
            ? "Already have an account?"
            : "Don't have an account?"}

          <button
            onClick={() => onNavigate(isRegister ? "login" : "register")}
          >
            {isRegister ? "Sign in" : "Create account"}
          </button>
        </div>

        <button
          className="back-home"
          onClick={() => onNavigate("home")}
        >
          ← Back to home
        </button>
      </div>
    </div>
  );
}

function Dashboard({
  user,
  onLogout,
  onAdmin
}: {
  user: User;
  onLogout: () => void;
  onAdmin: () => void;
}) {
  type WorkspaceView = "review" | "history" | "complexity" | "generation";
  const [view, setView] = useState<WorkspaceView>("review");
  const [selectedReviewId, setSelectedReviewId] = useState<string | null>(null);
  const [historyQuery, setHistoryQuery] = useState("");
  const [historyLanguage, setHistoryLanguage] = useState("all");
  const [historyError, setHistoryError] = useState("");
  const [historyLoading, setHistoryLoading] = useState(false);
  const [language, setLanguage] = useState("python");
  const [includeAI, setIncludeAI] = useState(false);
  const [code, setCode] = useState(samples.python);
  const [filename, setFilename] = useState("main.py");
  const [review, setReview] = useState<any>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState("all");
  const [tab, setTab] = useState("findings");

  const displayName = user?.name?.trim() || user?.email || "User";
  const avatarInitial = getUserInitial(user);

  async function loadHistory() {
    setHistoryLoading(true);
    setHistoryError("");
    try {
      const response = await apiRequest("/api/reviews");
      if (response.status === 401) { onLogout(); return; }
      if (!response.ok) throw new Error("Unable to load your review history. Please retry.");
      setHistory(await response.json());
    } catch (err: any) {
      setHistoryError(err.message || "Unable to load history.");
    } finally { setHistoryLoading(false); }
  }

  useEffect(() => {
    if (view === "history") loadHistory();
  }, [view]);

  function navigateWorkspace(next: WorkspaceView) {
    setView(next);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  const visibleHistory = history.filter(item =>
    item.filename.toLowerCase().includes(historyQuery.toLowerCase()) &&
    (historyLanguage === "all" || item.language === historyLanguage)
  );

  const filtered = useMemo(
    () =>
      review?.findings?.filter(
        (f: any) => filter === "all" || f.severity === filter
      ) || [],
    [review, filter]
  );

  function changeLang(value: string) {
    setLanguage(value);
    setCode(samples[value]);
    setFilename(
      value === "python" ? "main.py" :
      value === "javascript" ? "index.js" :
      value === "typescript" ? "index.ts" : "Main.java"
    );
    setReview(null);
  }

  async function run() {
    setLoading(true);
    setError("");
    setReview(null);

    try {
      const response = await apiRequest("/api/reviews", {
        method: "POST",
        body: JSON.stringify({
          code,
          language,
          filename,
          include_ai: includeAI
        })
      });

      const data = await response.json();

      if (response.status === 401) {
        onLogout();
        throw new Error("Your session expired. Please sign in again.");
      }

      if (!response.ok) {
        throw new Error(data.detail || "Review failed.");
      }

      setReview(data);

    } catch (err: any) {
      setError(err.message || "Request failed.");
    } finally {
      setLoading(false);
    }
  }

  async function upload(file?: File) {
    if (!file) return;

    const ext = file.name.split(".").pop()?.toLowerCase();

    const lang: Record<string, string> = {
      py: "python",
      js: "javascript",
      ts: "typescript",
      tsx: "typescript",
      java: "java"
    };

    if (!ext || !lang[ext]) {
      setError("Upload .py, .js, .ts, .tsx or .java files.");
      return;
    }

    setLanguage(lang[ext]);
    setCode(await file.text());
    setFilename(file.name);
    setReview(null);
    setError("");
  }

  return (
    <div className={`shell user-shell ${view === "history" ? "history-layout" : ""}`}>
      <aside>
        <div className="brand">
          <div className="logo"><ShieldCheck /></div>
          <div>
            <b>CodeGuard AI</b>
            <small>CODE INTELLIGENCE</small>
          </div>
        </div>

        <label>WORKSPACE</label>

        <button type="button" className={`nav ${view === "review" ? "active" : ""}`} aria-current={view === "review" ? "page" : undefined} onClick={() => navigateWorkspace("review")}>
          <Code2 /> Code review
        </button>
        <button type="button" className={`nav ${view === "history" ? "active" : ""}`} aria-current={view === "history" ? "page" : undefined} onClick={() => navigateWorkspace("history")}>
          <History /> Review history
        </button>
        <button type="button" className={`nav ${view === "complexity" ? "active" : ""}`} aria-current={view === "complexity" ? "page" : undefined} onClick={() => navigateWorkspace("complexity")}>
          <Gauge /> Complexity analysis
        </button>
        <button type="button" className={`nav ${view === "generation" ? "active" : ""}`} aria-current={view === "generation" ? "page" : undefined} onClick={() => navigateWorkspace("generation")}>
          <Sparkles /> Code strategies
        </button>

        <label>ANALYSIS ENGINES</label>

        <div className="engine">
          ● <span>Static analysis</span><small>ACTIVE</small>
        </div>

        <div className="engine blue">
          ● <span>AI review</span><small>OPTIONAL</small>
        </div>

        <div className="engine amber">
          ● <span>Security scan</span><small>ACTIVE</small>
        </div>

        {user?.role === "admin" && (
          <div className="nav" onClick={onAdmin}>
            <Users /> Admin dashboard
          </div>
        )}

        <div className="profile">
          <div className="avatar">{avatarInitial}</div>
          <div>
            {displayName}
            <small>
              {user?.role === "admin" ? "Administrator" : "Developer"}
            </small>
          </div>
        </div>

        <button className="logout-btn" onClick={onLogout}>
          <LogOut size={16} /> Sign out
        </button>
      </aside>

      <main>
        <header>
          <span>Workspace / <b>{
            view === "review" ? "Code review" :
            view === "history" ? "Review history" :
            view === "complexity" ? "Complexity analysis" : "Code strategies"
          }</b></span>
          <small>Welcome, {displayName}</small>
        </header>

        <div className="content">
          {view === "review" && <>
          <div className="heading">
            <div>
              <small className="eyebrow">
                <Sparkles size={13} /> INTELLIGENT CODE ANALYSIS
              </small>

              <h1>Smart code review</h1>

              <p>
                Find vulnerabilities, detect bugs, and improve code quality
                with hybrid AI analysis.
              </p>
            </div>

            <span className="privacy">
              {includeAI ? "AI review sends code to an external provider" : "Static review keeps code on your backend"}
            </span>
          </div>

          <div className="stats">
            <div>
              <small>SUPPORTED LANGUAGES</small>
              <b>4</b>
              <span>Python · JS · TS · Java</span>
            </div>

            <div>
              <small>ANALYSIS LAYERS</small>
              <b>3</b>
              <span>Heuristics · Linters · AI</span>
            </div>

            <div>
              <small>REVIEW MODE</small>
              <b>{includeAI ? "Hybrid" : "Static"}</b>
              <span>Static + optional LLM</span>
            </div>

            <div>
              <small>SOURCE SIZE</small>
              <b>{code.length.toLocaleString()}</b>
              <span>Characters in your editor</span>
            </div>
          </div>

          <div className="columns">
            <section className="panel">
              <div className="panelhead">
                <b><Terminal /> Source code</b>
                <span>{filename}</span>
              </div>

              <div className="toolbar">
                <select
                  value={language}
                  onChange={e => changeLang(e.target.value)}
                >
                  <option value="python">Python</option>
                  <option value="javascript">JavaScript</option>
                  <option value="typescript">TypeScript</option>
                  <option value="java">Java</option>
                </select>

                <input
                  value={filename}
                  onChange={e => setFilename(e.target.value)}
                />

                <label className="upload">
                  <UploadCloud /> Upload
                  <input
                    hidden
                    type="file"
                    accept=".py,.js,.ts,.tsx,.java"
                    onChange={e => upload(e.target.files?.[0])}
                  />
                </label>
              </div>

              <Editor
                height="430px"
                language={language}
                theme="vs-dark"
                value={code}
                onChange={value => setCode(value || "")}
                options={{
                  minimap: { enabled: false },
                  fontSize: 13,
                  automaticLayout: true,
                  padding: { top: 14 },
                  scrollBeyondLastLine: false
                }}
              />

              <div className="editorfoot">
                <span>● Editor ready</span>
                <span>
                  {code.split("\n").length} lines · {code.length} chars
                </span>
              </div>

              {error && (
                <div className="error">
                  <AlertTriangle /> {error}
                </div>
              )}

              <div className="runrow review-actions-row">
                <div className="review-action-buttons">
                  <label className={`ai-review-toggle ${includeAI ? "is-enabled" : ""} ${loading ? "is-disabled" : ""}`}>
                    <input
                      type="checkbox"
                      checked={includeAI}
                      disabled={loading}
                      onChange={e => setIncludeAI(e.target.checked)}
                      aria-describedby="ai-sharing-disclosure"
                    />
                    <Sparkles size={16} />
                    AI suggestions
                    <span className="ai-toggle-status">{includeAI ? "ON" : "OFF"}</span>
                  </label>
                  <button onClick={run} disabled={loading || !code.trim()}>
                    {loading
                      ? <><Loader2 className="spin" /> Analyzing</>
                      : <><Play /> Run code review</>}
                  </button>
                </div>
                <p id="ai-sharing-disclosure" className="ai-action-disclosure">
                  AI suggestions send your code, filename, and findings to the configured external AI provider. Analysis does not execute your code.
                </p>
              </div>
            </section>

            <section className="panel">
              <div className="panelhead">
                <b><Activity /> Review results</b>
                <span>
                  {review ? "COMPLETED" : "AWAITING REVIEW"}
                </span>
              </div>

              {!review ? (
                <div className="empty">
                  <div><ShieldCheck /></div>

                  <h3>Ready to inspect your code</h3>

                  <p>
                    Run a review to see detected issues, security risks
                    and actionable recommendations.
                  </p>

                  <span><CheckCircle2 /> Static checks</span>
                  <span><CheckCircle2 /> Security heuristics</span>
                  <span><CheckCircle2 /> Optional AI reasoning</span>
                </div>
              ) : (
                <div className="results">
                  <div className="score">
                    <div>
                      <small>CODE QUALITY SCORE</small>

                      <strong>
                        {review.quality_score}<i>/100</i>
                      </strong>

                      <p>{review.summary}</p>
                    </div>

                    <div
                      className="ring"
                      style={{
                        background: `conic-gradient(#43d6a5 ${review.quality_score * 3.6}deg,#253348 0deg)`
                      }}
                    >
                      <span>{review.quality_score}</span>
                    </div>
                  </div>

                  <div className="counts">
                    {["critical", "high", "medium", "low"].map(severity => (
                      <div key={severity}>
                        <b>
                          {review.metrics.severity_counts[severity] || 0}
                        </b>
                        <small>{severity}</small>
                      </div>
                    ))}
                  </div>

                  <div className="tabs">
                    <button
                      className={tab === "findings" ? "chosen" : ""}
                      onClick={() => setTab("findings")}
                    >
                      Findings ({review.findings.length})
                    </button>

                    <button
                      className={tab === "summary" ? "chosen" : ""}
                      onClick={() => setTab("summary")}
                    >
                      AI summary
                    </button>

                  </div>

                  {tab === "summary" ? (
                    <p className="summary">
                      {review.ai_summary ||
                        "AI review is not configured. Add provider credentials to backend/.env. Deterministic analysis has completed."}
                    </p>
                  ) : (
                    <>
                      <div className="filter">
                        <span>Filter severity</span>

                        <select
                          value={filter}
                          onChange={e => setFilter(e.target.value)}
                        >
                          <option value="all">All findings</option>

                          {["critical", "high", "medium", "low", "info"].map(s => (
                            <option key={s} value={s}>{s}</option>
                          ))}
                        </select>
                      </div>

                      <div className="findings">
                        {filtered.length ? (
                          filtered.map((finding: any) => (
                            <article key={finding.id}>
                              <div className="findingtop">
                                <span className={"sev " + finding.severity}>
                                  {finding.severity}
                                </span>
                                <small>{finding.source}</small>
                              </div>

                              <b>{finding.title}</b>
                              <p>{finding.message}</p>

                              {finding.line && (
                                <small className="line">
                                  Line {finding.line}
                                </small>
                              )}

                              {finding.suggestion && (
                                <div className="suggest">
                                  <b>Recommendation</b>
                                  <p>{finding.suggestion}</p>
                                </div>
                              )}
                            </article>
                          ))
                        ) : (
                          <div className="none">
                            No findings in this category.
                          </div>
                        )}
                      </div>
                    </>
                  )}

                  <div className="resultfoot">
                    <button className="secondary-btn" onClick={() => downloadReviewReport(review)}>Download report (.txt)</button>
                    <button className="secondary-btn" onClick={() => navigateWorkspace("complexity")}>Open full complexity analysis</button>
                    {review.metrics.lines_of_code} lines analyzed
                    <span>{review.metrics.analysis_mode}</span>
                  </div>
                </div>
              )}
            </section>
          </div>

          </>}
          {view === "complexity" && (
            <ComplexityWorkspace
              initialCode={code}
              initialLanguage={language}
              onLogout={onLogout}
            />
          )}
          {view === "generation" && <CodeGenerationWorkspace onLogout={onLogout} />}
          {view === "history" && <>
            <div className="heading">
              <div>
                <small className="eyebrow"><History size={14} /> YOUR WORKSPACE</small>
                <h1>Review history</h1>
                <p>Browse your saved reviews, scores, and submission dates.</p>
              </div>
              <button className="primary-btn" onClick={() => navigateWorkspace("review")}><Code2 size={16} /> New review</button>
            </div>
            {selectedReviewId ? <SavedReviewDetails reviewId={selectedReviewId} onBack={() => setSelectedReviewId(null)} onLogout={onLogout} /> : <section className="panel user-history">
              <div className="panelhead"><b><History /> Saved reviews</b><span>Latest {history.length} reviews</span></div>
              <div className="history-controls">
                <label>Search filename<input type="search" value={historyQuery} placeholder="Search reviews..." onChange={e => setHistoryQuery(e.target.value)} /></label>
                <label>Language<select value={historyLanguage} onChange={e => setHistoryLanguage(e.target.value)}>
                  <option value="all">All languages</option>
                  {Object.keys(samples).map(lang => <option key={lang} value={lang}>{lang}</option>)}
                </select></label>
                <button className="secondary-btn" disabled={historyLoading} onClick={loadHistory}>{historyLoading ? "Loading..." : "Refresh"}</button>
              </div>
              {historyError && <p className="error" role="alert">{historyError}</p>}
              {historyLoading ? <div className="history-empty" role="status"><Loader2 className="spin" /><p>Loading your reviews...</p></div> : !historyError && (
                visibleHistory.length ? <div className="user-table-wrap" tabIndex={0} role="region" aria-label="Scrollable review history"><table className="user-history-table">
                  <thead><tr><th>File</th><th>Language</th><th>Quality score</th><th>Reviewed on</th><th>Actions</th></tr></thead>
                  <tbody>{visibleHistory.map(item => <tr key={item.id}>
                    <td><span className="history-file"><FileCode2 size={18} />{item.filename}</span></td>
                    <td><span className="language-tag">{item.language}</span></td>
                    <td><span className={`quality-badge ${item.quality_score >= 80 ? "good" : item.quality_score >= 50 ? "fair" : "poor"}`}>{item.quality_score}<small> / 100</small></span></td>
                    <td><time dateTime={item.created_at}>{new Date(item.created_at).toLocaleString()}</time></td>
                    <td><button className="secondary-btn" onClick={() => setSelectedReviewId(item.id)} aria-label={`View review for ${item.filename}`}>View details</button></td>
                  </tr>)}</tbody>
                </table></div> : <div className="history-empty"><History size={30} /><h3>{history.length ? "No matching reviews" : "Your history starts here"}</h3><p>{history.length ? "Try a different filename or language." : "Run your first code review and the results will appear here."}</p></div>
              )}
              {!historyLoading && !historyError && <div className="history-total">Showing {visibleHistory.length} of {history.length} recent reviews</div>}
            </section>}
          </>}

          <footer>
            CodeGuard AI · Hybrid code intelligence · Local development MVP
          </footer>
        </div>
      </main>
    </div>
  );
}

function ComplexityWorkspace({
  initialCode,
  initialLanguage,
  onLogout,
}: {
  initialCode: string;
  initialLanguage: string;
  onLogout: () => void;
}) {
  const [code, setCode] = useState(initialCode);
  const [language, setLanguage] = useState(initialLanguage);
  const [analysis, setAnalysis] = useState<ComplexityAnalysis | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function runAnalysis() {
    setLoading(true);
    setError("");
    setAnalysis(null);
    try {
      const response = await apiRequest("/api/complexity", {
        method: "POST",
        body: JSON.stringify({ code, language }),
      });
      const data = await response.json();
      if (response.status === 401) {
        onLogout();
        return;
      }
      if (!response.ok) {
        throw new Error(data.detail || "Complexity analysis failed.");
      }
      setAnalysis(data);
    } catch (err: any) {
      setError(err.message || "Unable to analyze this code.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <div className="heading">
        <div>
          <small className="eyebrow"><Gauge size={14} /> STATIC ALGORITHM INTELLIGENCE</small>
          <h1>Complexity analysis</h1>
          <p>Inspect time, auxiliary space, algorithm patterns, and uncertainty function by function.</p>
        </div>
        <span className="privacy">Code is analyzed statically and never executed</span>
      </div>
      <section className="panel complexity-workspace">
        <div className="panelhead">
          <b><Terminal /> Source code</b>
          <span>{language.toUpperCase()}</span>
        </div>
        <div className="toolbar">
          <select value={language} onChange={event => setLanguage(event.target.value)}>
            <option value="python">Python</option>
            <option value="javascript">JavaScript</option>
            <option value="typescript">TypeScript</option>
            <option value="java">Java</option>
          </select>
          <span className="complexity-source-note">External calls and runtime data may not be statically inferable.</span>
        </div>
        <Editor
          height="420px"
          language={language}
          theme="vs-dark"
          value={code}
          onChange={value => setCode(value || "")}
          options={{
            minimap: { enabled: false },
            fontSize: 13,
            automaticLayout: true,
            padding: { top: 14 },
            scrollBeyondLastLine: false,
          }}
        />
        <div className="editorfoot">
          <span>{code.split("\n").length} lines · {code.length.toLocaleString()} characters</span>
          <button className="primary-btn" disabled={loading || !code.trim()} onClick={runAnalysis}>
            {loading ? <><Loader2 className="spin" /> Analyzing</> : <><Play size={15} /> Analyze complexity</>}
          </button>
        </div>
        {error && <div className="error" role="alert"><AlertTriangle /> {error}</div>}
      </section>
      {analysis && (
        <section className="panel complexity-result-panel">
          <div className="panelhead">
            <b><Activity /> Analysis results</b>
            <span>{analysis.functions.length} FUNCTION{analysis.functions.length === 1 ? "" : "S"}</span>
          </div>
          <div className="complexity-result-content">
            <ComplexityAnalysisPanel analysis={analysis} />
          </div>
        </section>
      )}
    </>
  );
}

type GeneratedVariant = {
  strategy: "brute_force" | "better" | "optimal";
  code: string;
  explanation: string;
  time_complexity: string;
  space_complexity: string;
  tradeoffs: string;
  assumptions: string[];
  complexity_analysis: ComplexityAnalysis;
};

function CodeGenerationWorkspace({ onLogout }: { onLogout: () => void }) {
  const [goal, setGoal] = useState("");
  const [sourceCode, setSourceCode] = useState("");
  const [language, setLanguage] = useState("python");
  const [variants, setVariants] = useState<GeneratedVariant[]>([]);
  const [limitations, setLimitations] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState("");

  async function generate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    setError("");
    setVariants([]);
    setLimitations([]);
    try {
      const response = await apiRequest("/api/code-generation", {
        method: "POST",
        body: JSON.stringify({ goal, source_code: sourceCode, language }),
      });
      const data = await response.json();
      if (response.status === 401) {
        onLogout();
        return;
      }
      if (!response.ok) {
        throw new Error(data.detail || "Code generation failed.");
      }
      setVariants(data.variants);
      setLimitations(data.limitations || []);
    } catch (err: any) {
      setError(err.message || "Unable to generate code.");
    } finally {
      setLoading(false);
    }
  }

  async function copyVariant(strategy: string, value: string) {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(strategy);
      window.setTimeout(() => setCopied(current => current === strategy ? "" : current), 1800);
    } catch {
      setError("Could not copy code. Check clipboard permissions and try again.");
    }
  }

  const titles = {
    brute_force: "Brute force",
    better: "Better",
    optimal: "Optimal",
  };

  return (
    <>
      <div className="heading">
        <div>
          <small className="eyebrow"><Sparkles size={14} /> AI-ASSISTED IMPLEMENTATION</small>
          <h1>Code strategies</h1>
          <p>Compare a straightforward baseline with improved and optimal approaches.</p>
        </div>
        <span className="privacy">Your task and optional code are sent to the configured AI provider</span>
      </div>
      <form className="panel generation-form" onSubmit={generate}>
        <div className="panelhead">
          <b><Code2 /> Describe the task</b>
          <span>THREE APPROACHES</span>
        </div>
        <div className="generation-fields">
          <label>
            Problem or required behavior
            <textarea
              value={goal}
              onChange={event => setGoal(event.target.value)}
              placeholder="Describe the input, expected output, constraints, and edge cases..."
              minLength={5}
              maxLength={12000}
              required
              rows={5}
            />
          </label>
          <label>
            Existing code (optional)
            <textarea
              className="generation-source"
              value={sourceCode}
              onChange={event => setSourceCode(event.target.value)}
              placeholder="Paste starter code or an implementation to improve..."
              maxLength={30000}
              rows={7}
            />
          </label>
          <label className="generation-language">
            Language
            <select value={language} onChange={event => setLanguage(event.target.value)}>
              <option value="python">Python</option>
              <option value="javascript">JavaScript</option>
              <option value="typescript">TypeScript</option>
              <option value="java">Java</option>
            </select>
          </label>
        </div>
        <div className="generation-actions">
          <span><AlertTriangle size={14} /> Review and test generated code before using it.</span>
          <button className="primary-btn" disabled={loading || !goal.trim()}>
            {loading ? <><Loader2 className="spin" /> Generating</> : <><Sparkles size={15} /> Generate strategies</>}
          </button>
        </div>
        {error && <div className="error" role="alert"><AlertTriangle /> {error}</div>}
      </form>

      {limitations.length > 0 && (
        <div className="generation-limitations" role="status">
          <b>Assumptions to verify</b>
          <ul>{limitations.map((item, index) => <li key={index}>{item}</li>)}</ul>
        </div>
      )}
      {variants.length > 0 && (
        <div className="generation-results">
          {variants.map(variant => (
            <section className="panel generation-card" key={variant.strategy}>
              <div className="panelhead">
                <b><Code2 /> {titles[variant.strategy]}</b>
                <button className="secondary-btn" type="button" onClick={() => copyVariant(variant.strategy, variant.code)}>
                  <Copy size={14} /> {copied === variant.strategy ? "Copied" : "Copy code"}
                </button>
              </div>
              <div className="generation-code">
                <Editor
                  height={`${Math.min(420, Math.max(180, variant.code.split("\n").length * 19))}px`}
                  language={language}
                  theme="vs-dark"
                  value={variant.code}
                  options={{ readOnly: true, minimap: { enabled: false }, fontSize: 12, automaticLayout: true, scrollBeyondLastLine: false }}
                />
              </div>
              <div className="generation-card-body">
                <p>{variant.explanation}</p>
                <div className="generation-complexities">
                  <span><small>AI estimate · time</small><b>{variant.time_complexity}</b></span>
                  <span><small>AI estimate · space</small><b>{variant.space_complexity}</b></span>
                  <span><small>Static estimate · time</small><b>{variant.complexity_analysis.time_complexity.worst_case}</b></span>
                  <span><small>Static estimate · auxiliary space</small><b>{variant.complexity_analysis.space_complexity.auxiliary_space}</b></span>
                </div>
                {variant.tradeoffs && <p><strong>Tradeoffs:</strong> {variant.tradeoffs}</p>}
                {variant.assumptions.length > 0 && (
                  <div><strong>Assumptions</strong><ul>{variant.assumptions.map((item, index) => <li key={index}>{item}</li>)}</ul></div>
                )}
                {variant.complexity_analysis.limitations.length > 0 && (
                  <details className="complexity-limitations">
                    <summary>Static analysis limitations</summary>
                    <ul>{variant.complexity_analysis.limitations.map((item, index) => <li key={index}>{item}</li>)}</ul>
                  </details>
                )}
              </div>
            </section>
          ))}
        </div>
      )}
    </>
  );
}

function ComplexityAnalysisPanel({
  analysis
}: {
  analysis?: ComplexityAnalysis | null;
}) {
  if (!analysis) {
    return (
      <section className="complexity-analysis">
        <p className="complexity-empty">
          Complexity details are unavailable for this review.
        </p>
      </section>
    );
  }

  const caseByFunction = (caseName: "best_case" | "average_case") =>
    analysis.functions.length > 1
      ? analysis.functions.map(fn => `${fn.name}: ${fn.time_complexity[caseName]}`).join(" · ")
      : analysis.time_complexity[caseName];
  const caseDetail = analysis.functions.length > 1
    ? "Individual function estimates; no entry-point total is inferred"
    : "Estimated from the implementation where supported";
  const cards = [
    { title: "Time complexity", value: analysis.time_complexity.worst_case, detail: "Estimated worst case" },
    { title: "Space complexity", value: analysis.space_complexity.auxiliary_space, detail: "Additional allocated space" },
    { title: "Best case", value: caseByFunction("best_case"), detail: caseDetail },
    { title: "Average case", value: caseByFunction("average_case"), detail: caseDetail },
    { title: "Worst case", value: analysis.time_complexity.worst_case, detail: "Structural upper-bound estimate" },
    { title: "Analysis confidence", value: `${Math.round(analysis.confidence * 100)}%`, detail: "Confidence in this static estimate" }
  ];
  const uncertainty = analysis.limitations.find(item =>
    /not modeled|could not|unknown|unbounded|opaque|dynamic execution|syntax error/i.test(item)
  );

  return (
    <section className="complexity-analysis" aria-label="Complexity analysis">
      <div className="complexity-disclaimer">
        <Activity size={16} />
        <span>Static estimate only — submitted code is not executed or timed. External database and service work may be excluded or unknown.</span>
      </div>

      {analysis.time_complexity.worst_case === "Unknown" && (
        <div className="complexity-uncertain" role="status">
          <AlertTriangle size={16} />
          <span>
            <strong>Unable to estimate confidently.</strong>{" "}
            {uncertainty || "Some operations cannot be modeled from the available source structure."}
          </span>
        </div>
      )}

      <div className="complexity-cards">
        {cards.map(card => (
          <article className="complexity-card" key={card.title}>
            <small>{card.title}</small>
            <strong>{card.value}</strong>
            <span>{card.detail}</span>
          </article>
        ))}
      </div>

      <div className="complexity-explanations">
        <article>
          <h3>Time estimate</h3>
          <p>{analysis.time_complexity.explanation}</p>
          <small>{Math.round(analysis.time_complexity.confidence * 100)}% time-analysis confidence</small>
        </article>
        <article>
          <h3>Space estimate</h3>
          <p>{analysis.space_complexity.explanation}</p>
          <small>
            Output: {analysis.space_complexity.output_space} · {analysis.space_complexity.input_space}
          </small>
        </article>
      </div>

      {analysis.functions.length > 0 && (
        <div className="complexity-detail-group">
          <h3>Function estimates</h3>
          <div className="complexity-function-list">
            {analysis.functions.map(fn => (
              <article key={`${fn.name}-${fn.line}`}>
                <div>
                  <strong>{fn.name}</strong>
                  <small>Line {fn.line}</small>
                </div>
                <span>Time {fn.time_complexity.worst_case}</span>
                <span>Space {fn.space_complexity.auxiliary_space}</span>
                <span>Best {fn.time_complexity.best_case}</span>
                <span>Average {fn.time_complexity.average_case}</span>
                <span>Confidence {Math.round(fn.time_complexity.confidence * 100)}%</span>
                <p>{fn.time_complexity.explanation}</p>
              </article>
            ))}
          </div>
        </div>
      )}

      <div className="complexity-detail-group">
        <h3>Detected algorithm patterns</h3>
        {analysis.algorithm_patterns.length ? (
          <div className="complexity-pattern-list">
            {analysis.algorithm_patterns.map((pattern, index) => (
              <article key={`${pattern.name}-${pattern.line ?? index}`}>
                <div>
                  <strong>{pattern.name}</strong>
                  {pattern.line != null && <small>Line {pattern.line}</small>}
                </div>
                <p>{pattern.description}</p>
              </article>
            ))}
          </div>
        ) : (
          <p className="complexity-muted">No recognizable algorithm pattern was detected.</p>
        )}
      </div>

      {analysis.optimization_observations.length > 0 && (
        <div className="complexity-detail-group">
          <h3>Optimization observations</h3>
          <ul>{analysis.optimization_observations.map((item, index) => <li key={index}>{item}</li>)}</ul>
        </div>
      )}

      {analysis.limitations.length > 0 && (
        <details className="complexity-limitations">
          <summary>Limitations and assumptions ({analysis.limitations.length})</summary>
          <ul>{analysis.limitations.map((item, index) => <li key={index}>{item}</li>)}</ul>
        </details>
      )}
    </section>
  );
}

function SavedReviewDetails({ reviewId, onBack, onLogout, admin = false }: {
  reviewId: string; onBack: () => void; onLogout: () => void; admin?: boolean;
}) {
  const [result, setResult] = useState<SavedReview | null>(null);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setResult(null); setError("");
    apiRequest(`/api/${admin ? "admin/" : ""}reviews/${encodeURIComponent(reviewId)}`, { signal: controller.signal }).then(async response => {
      if (response.status === 401) { onLogout(); return; }
      if (!response.ok) throw new Error(response.status === 404 ? "This review is no longer available." : "Unable to load this review. Please retry.");
      const data = await response.json();
      if (!controller.signal.aborted) setResult(data);
    }).catch(err => { if (!controller.signal.aborted) setError(err.message || "Unable to load review."); });
    return () => controller.abort();
  }, [reviewId, retry, admin]);

  return <section className="panel saved-review">
    <div className="panelhead">
      <button className="secondary-btn" onClick={onBack}>{admin ? "← Back to reviews" : "← Back to history"}</button>
      {result && <button className="primary-btn" onClick={() => downloadReviewReport(result)}>Download report (.txt)</button>}
    </div>
    {error ? <div className="history-empty"><p role="alert">{error}</p><button className="secondary-btn" onClick={() => setRetry(value => value + 1)}>Retry</button></div> : !result ? <div className="history-empty" role="status"><Loader2 className="spin" /><p>Loading review details...</p></div> : <div className="saved-review-body">
      <h2><FileCode2 size={22} /> {result.filename}</h2>
      {admin && <p className="saved-review-prose">Submitted by {result.user_name || "Unknown user"}{result.user_email ? ` · ${result.user_email}` : ""}</p>}
      <div className="saved-review-meta"><span>{result.language}</span><span>{new Date(result.created_at).toLocaleString()}</span><span>{result.metrics?.analysis_mode || "Analysis mode not recorded"}</span></div>
      <div className="saved-review-score"><strong>{result.quality_score}<small> / 100</small></strong><span>{result.findings.length} findings</span></div>
      <h3>Review summary</h3><p className="saved-review-prose">{result.summary}</p>
      {result.ai_summary && <><h3>AI summary</h3><p className="saved-review-prose">{result.ai_summary}</p></>}
      <h3>Complexity analysis</h3>
      <ComplexityAnalysisPanel analysis={result.complexity_analysis} />
      <h3>Findings & suggestions</h3>
      {result.findings.length ? <div className="saved-findings">{result.findings.map((finding, index) => <article key={`${finding.id}-${index}`}>
        <div className="findingtop"><span className={`sev ${finding.severity}`}>{finding.severity}</span><small>{finding.source} · {finding.category}{finding.line != null ? ` · Line ${finding.line}` : ""}</small></div>
        <h4>{finding.title}</h4><p className="saved-review-prose">{finding.message}</p>
        {finding.suggestion && <div className="saved-suggestion"><b>Suggested improvement</b><p className="saved-review-prose">{finding.suggestion}</p></div>}
      </article>)}</div> : <p className="saved-review-prose">No findings were recorded for this review.</p>}
    </div>}
  </section>;
}

type BasicSettings = {
  ai_provider: "groq" | "gemini";
  groq_model: string;
  gemini_model: string;
  ai_enabled: boolean;
  max_code_chars: number;
  allow_registration: boolean;
};

function SystemSettingsPanel({ onLogout }: { onLogout: () => void }) {
  const [config, setConfig] = useState<BasicSettings | null>(null);
  const [models, setModels] = useState<string[]>([]);
  const [modelNote, setModelNote] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setError("");
    apiRequest("/api/admin/settings").then(async response => {
      if (response.status === 401) { onLogout(); return; }
      if (!response.ok) throw new Error("Unable to load settings.");
      const data = await response.json();
      if (!cancelled) setConfig(data);
    }).catch(err => { if (!cancelled) setError(err.message); });
    return () => { cancelled = true; };
  }, [retry]);

  useEffect(() => {
    if (!config) return;
    let cancelled = false;
    setModels([]);
    setModelNote("Loading available models...");
    apiRequest(`/api/admin/settings/models/${config.ai_provider}`).then(async response => {
      if (response.status === 401) { onLogout(); return; }
      if (!response.ok) throw new Error("Could not load models. Enter a model ID manually.");
      const data = await response.json();
      if (!cancelled) { setModels(data.models); setModelNote(data.message); }
    }).catch(err => { if (!cancelled) setModelNote(err.message); });
    return () => { cancelled = true; };
  }, [config?.ai_provider]);

  function update(change: Partial<BasicSettings>) {
    setConfig(current => current ? { ...current, ...change } : current);
    setMessage("");
    setError("");
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const action = (event.nativeEvent as SubmitEvent).submitter?.getAttribute("value") || "save";
    setBusy(action); setError(""); setMessage("");
    try {
      const response = await apiRequest(`/api/admin/settings${action === "test" ? "/test" : ""}`, {
        method: action === "test" ? "POST" : "PUT", body: JSON.stringify(config)
      });
      if (response.status === 401) { onLogout(); return; }
      const data = await response.json();
      if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Check the model IDs and code size (100–100,000 characters).");
      if (action === "save") setConfig(data);
      setMessage(action === "test" ? data.message : "Settings saved. Changes are now active.");
    } catch (err: any) { setError(err.message || "Unable to connect to the server."); }
    finally { setBusy(""); }
  }

  return <section className="panel admin-section">
    <div className="panelhead"><b><ShieldCheck /> System settings</b><span>PLATFORM PREFERENCES</span></div>
    {!config ? <div className="settings-form">
      {error ? <><p role="alert">{error}</p><button className="admin-small-button" onClick={() => setRetry(value => value + 1)}>Retry</button></> : <p>Loading settings...</p>}
    </div> : <form className="settings-form" onSubmit={submit}>
      <fieldset disabled={!!busy}>
        <label htmlFor="settings-provider">AI provider</label>
        <select id="settings-provider" value={config.ai_provider} onChange={e => update({ ai_provider: e.target.value as "groq" | "gemini" })}>
          <option value="groq">Groq</option><option value="gemini">Gemini</option>
        </select>
        <label htmlFor="settings-model">AI model</label>
        <input id="settings-model" list="provider-models" required maxLength={150} pattern="\S+" value={config[`${config.ai_provider}_model`]} onChange={e => update({ [`${config.ai_provider}_model`]: e.target.value })} aria-describedby="model-note" />
        <datalist id="provider-models">{models.map(model => <option key={model} value={model} />)}</datalist>
        <small id="model-note">{modelNote}</small>
        <label className="settings-toggle"><input type="checkbox" checked={config.ai_enabled} onChange={e => update({ ai_enabled: e.target.checked })} /><span>Enable AI review<small>Users still choose whether to share code for AI review.</small></span></label>
        <label htmlFor="settings-code-size">Maximum code size (characters)</label>
        <input id="settings-code-size" type="number" min={100} max={100000} step={1} required value={config.max_code_chars || ""} onChange={e => update({ max_code_chars: Number(e.target.value) })} />
        <small>Between 100 and 100,000 characters per review.</small>
        <label className="settings-toggle"><input type="checkbox" checked={config.allow_registration} onChange={e => update({ allow_registration: e.target.checked })} /><span>Allow new registrations<small>Existing accounts can still sign in when this is off.</small></span></label>
        <div className="settings-actions">
          <button className="primary-btn" type="submit" value="save">{busy === "save" ? "Saving..." : "Save Settings"}</button>
          <button className="admin-small-button" type="submit" value="test">{busy === "test" ? "Testing..." : "Test AI Connection"}</button>
        </div>
        <small>The connection test uses the selected model without saving changes. API keys stay on the server.</small>
      </fieldset>
      {error && <p className="error admin-error" role="alert">{error}</p>}
      {message && <p className="settings-success" role="status">{message}</p>}
    </form>}
  </section>;
}

function AdminPage({
  user,
  onLogout,
}: {
  user: User;
  onLogout: () => void;
  onDashboard: () => void;
}) {
  const [section, setSection] = useState("dashboard");
  const [stats, setStats] = useState<any>(null);
  const [users, setUsers] = useState<any[]>([]);
  const [reviews, setReviews] = useState<any[]>([]);
  const [selectedUser, setSelectedUser] = useState<any>(null);
  const [userAnalytics, setUserAnalytics] = useState<any>(null);
  const [selectedReview, setSelectedReview] = useState<any>(null);
  const [languageFilter, setLanguageFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionLoading, setActionLoading] = useState<number | null>(null);

  const displayName = user?.name?.trim() || user?.email || "Admin";
  const avatarInitial = getUserInitial(user);

  async function loadDashboard() {
    setLoading(true);
    setError("");

    try {
      const [statsResponse, usersResponse, reviewsResponse] =
        await Promise.all([
          apiRequest("/api/admin/stats"),
          apiRequest("/api/admin/users"),
          apiRequest("/api/admin/reviews"),
        ]);

      if (
        statsResponse.status === 401 ||
        usersResponse.status === 401 ||
        reviewsResponse.status === 401
      ) {
        onLogout();
        return;
      }

      if (
        !statsResponse.ok ||
        !usersResponse.ok ||
        !reviewsResponse.ok
      ) {
        throw new Error("Unable to load administrator data.");
      }

      const [statsData, usersData, reviewsData] = await Promise.all([
        statsResponse.json(),
        usersResponse.json(),
        reviewsResponse.json(),
      ]);

      setStats(statsData);
      setUsers(usersData.users || []);
      setReviews(reviewsData.reviews || []);

      if (section === "user-analytics" && selectedUser) {
        await openUserAnalytics(selectedUser);
      }
    } catch (err: any) {
      setError(err.message || "Unable to connect to the server.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadDashboard();
  }, []);

  async function toggleUserStatus(target: any) {
    const nextStatus = !Boolean(target.is_active);

    if (
      !window.confirm(
        `Are you sure you want to ${
          nextStatus ? "activate" : "deactivate"
        } ${target.name}?`
      )
    ) {
      return;
    }

    setActionLoading(target.id);
    setError("");

    try {
      const response = await apiRequest(
        `/api/admin/users/${target.id}/status`,
        {
          method: "PATCH",
          body: JSON.stringify({ is_active: nextStatus }),
        }
      );

      const data = await response.json();

      if (response.status === 401) {
        onLogout();
        return;
      }

      if (!response.ok) {
        throw new Error(data.detail || "Unable to update account.");
      }

      await loadDashboard();
    } catch (err: any) {
      setError(err.message || "Account update failed.");
    } finally {
      setActionLoading(null);
    }
  }

  async function openUserAnalytics(target: any) {
    setSelectedUser(target);
    setUserAnalytics(null);
    setSection("user-analytics");
    setError("");

    try {
      const response = await apiRequest(
        `/api/admin/users/${target.id}/analytics`
      );

      if (response.status === 401) {
        onLogout();
        return;
      }

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Unable to load user analytics.");
      }

      setUserAnalytics(data);
    } catch (err: any) {
      setError(err.message || "Unable to load user analytics.");
    }
  }

  function openReview(reviewId: string) {
    setSelectedReview(reviewId);
    setError("");
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function navigate(value: string) {
    setSection(value);
    setError("");
    setSelectedReview(null);
  }

  const filteredReviews =
    languageFilter === "all"
      ? reviews
      : reviews.filter(
          review => review.language === languageFilter
        );

  const recentReviews = stats?.recent_reviews || [];
  const languageUsage = stats?.language_usage || {};

  return (
    <div className={`shell admin-shell ${section === "reviews" || section === "users" ? "monitor-layout" : ""}`}>
      <aside>
        <div className="brand">
          <div className="logo">
            <ShieldCheck />
          </div>
          <div>
            <b>CodeGuard AI</b>
            <small>ADMINISTRATION</small>
          </div>
        </div>

        <label>ADMIN WORKSPACE</label>

        <button type="button"
          className={`nav ${section === "dashboard" ? "active" : ""}`}
          onClick={() => navigate("dashboard")}
        >
          <Activity /> Dashboard
        </button>

        <button type="button"
          className={`nav ${
            section === "users" || section === "user-analytics"
              ? "active"
              : ""
          }`}
          onClick={() => navigate("users")}
        >
          <Users /> Manage users
        </button>

        <button type="button"
          className={`nav ${section === "reviews" ? "active" : ""}`}
          onClick={() => navigate("reviews")}
        >
          <History /> Review monitoring
        </button>

        <button type="button"
          className={`nav ${section === "settings" ? "active" : ""}`}
          onClick={() => navigate("settings")}
        >
          <ShieldCheck /> System settings
        </button>

        <div className="admin-sidebar-note">
          <ShieldCheck size={15} />
          <span>Protected administrator workspace</span>
        </div>

        <div className="profile">
          <div className="avatar">{avatarInitial}</div>
          <div>
            {displayName}
            <small>Administrator</small>
          </div>
        </div>

        <button className="logout-btn" onClick={onLogout}>
          <LogOut size={16} /> Sign out
        </button>
      </aside>

      <main>
        <header>
          <span>
            Administration /{" "}
            <b>
              {section === "dashboard" && "Dashboard"}
              {section === "users" && "Manage users"}
              {section === "reviews" && "Review monitoring"}
              {section === "user-analytics" && "User analytics"}
              {section === "settings" && "System settings"}
            </b>
          </span>

          <small>● Administrator authenticated</small>
        </header>

        <div className="content">
          <div className="heading">
            <div>
              <small className="eyebrow">
                <ShieldCheck size={13} /> SYSTEM ADMINISTRATION
              </small>

              <h1>
                {section === "dashboard" && "Admin dashboard"}
                {section === "users" && "Manage users"}
                {section === "reviews" && "Review monitoring"}
                {section === "user-analytics" && "User analytics"}
                {section === "settings" && "System settings"}
              </h1>

              <p>
                {section === "dashboard" &&
                  "Monitor platform activity and system performance."}
                {section === "users" &&
                  "Manage registered accounts and inspect individual user performance."}
                {section === "reviews" &&
                  "Monitor code review submissions across the platform."}
                {section === "user-analytics" &&
                  "Inspect individual user activity and review performance."}
                {section === "settings" &&
                  "Configure platform options and analysis settings."}
              </p>
            </div>

            <button
              className="admin-refresh"
              onClick={loadDashboard}
              disabled={loading}
            >
              <Activity size={15} /> Refresh data
            </button>
          </div>

          {error && (
            <div className="error admin-error">
              <AlertTriangle /> {error}
            </div>
          )}

          {loading ? (
            <section className="panel admin-loading">
              <Loader2 className="spin" />
              <p>Loading administrator workspace...</p>
            </section>
          ) : (
            <>
              {/* DASHBOARD */}
              {section === "dashboard" && (
                <>
                  <div className="stats admin-stats">
                    <div>
                      <small>TOTAL USERS</small>
                      <b>{stats?.total_users ?? 0}</b>
                      <span>Registered accounts</span>
                    </div>

                    <div>
                      <small>ACTIVE USERS</small>
                      <b>{stats?.active_users ?? 0}</b>
                      <span>Enabled accounts</span>
                    </div>

                    <div>
                      <small>TOTAL REVIEWS</small>
                      <b>{stats?.total_reviews ?? 0}</b>
                      <span>Submitted reviews</span>
                    </div>

                    <div>
                      <small>AVERAGE QUALITY</small>
                      <b>
                        {Number(stats?.average_quality ?? 0).toFixed(2)}
                      </b>
                      <span>Average score out of 100</span>
                    </div>
                  </div>

                  {/* DASHBOARD OVERVIEW CARDS */}
                  <div className="admin-dashboard-grid">

                    {/* ACCOUNT OVERVIEW */}
                    <section className="panel admin-dashboard-card">
                      <div className="panelhead">
                        <b><Users /> Account overview</b>
                        <span>USER STATUS</span>
                      </div>

                      <div className="admin-overview-body">
                        <div>
                          <span>Active accounts</span>
                          <strong>{stats?.active_users ?? 0}</strong>
                        </div>

                        <div>
                          <span>Inactive accounts</span>
                          <strong>{stats?.inactive_users ?? 0}</strong>
                        </div>

                        <div>
                          <span>Administrators</span>
                          <strong>{stats?.admin_users ?? 0}</strong>
                        </div>
                      </div>

                      <button
                        className="admin-text-button"
                        onClick={() => navigate("users")}
                      >
                        Manage accounts <ArrowRight size={14} />
                      </button>
                    </section>

                    {/* REVIEW ACTIVITY */}
                    <section className="panel admin-dashboard-card">
                      <div className="panelhead">
                        <b><Code2 /> Review activity</b>
                        <span>LAST 7 DAYS</span>
                      </div>

                      <div className="admin-overview-body">
                        <div>
                          <span>Reviews submitted</span>
                          <strong>
                            {stats?.reviews_last_7_days ?? 0}
                          </strong>
                        </div>

                        <div>
                          <span>Total reviews</span>
                          <strong>{stats?.total_reviews ?? 0}</strong>
                        </div>

                        <div>
                          <span>Average quality</span>
                          <strong>
                            {Number(
                              stats?.average_quality ?? 0
                            ).toFixed(2)}/100
                          </strong>
                        </div>
                      </div>

                      <button
                        className="admin-text-button"
                        onClick={() => navigate("reviews")}
                      >
                        Monitor reviews <ArrowRight size={14} />
                      </button>
                    </section>

                    {/* LANGUAGE USAGE */}
                    <section className="panel admin-dashboard-card">
                      <div className="panelhead">
                        <b><Activity /> Language usage</b>
                        <span>REVIEW BREAKDOWN</span>
                      </div>

                      <div className="admin-language-grid">
                        {Object.entries(languageUsage).length > 0 ? (
                          Object.entries(languageUsage).map(
                            ([language, count]) => (
                              <div key={language}>
                                <span>{language}</span>
                                <strong>{String(count)}</strong>
                              </div>
                            )
                          )
                        ) : (
                          <p>No language activity available yet.</p>
                        )}
                      </div>
                    </section>

                    {/* RECENT REVIEWS */}
                    <section className="panel admin-dashboard-card">
                      <div className="panelhead">
                        <b><History /> Recent submissions</b>
                        <span>
                          {stats?.total_reviews ?? 0} TOTAL
                        </span>
                      </div>

                      <div className="admin-table-wrap admin-recent-table">
                        <table className="admin-table">
                          <thead>
                            <tr>
                              <th>USER</th>
                              <th>FILE</th>
                              <th>LANGUAGE</th>
                              <th>SCORE</th>
                            </tr>
                          </thead>

                          <tbody>
                            {recentReviews.slice(0, 5).map(
                              (review: any) => (
                                <tr key={review.id}>
                                  <td>{review.user_name}</td>
                                  <td>{review.filename}</td>
                                  <td>{review.language}</td>
                                  <td>{review.quality_score}/100</td>
                                </tr>
                              )
                            )}

                            {!recentReviews.length && (
                              <tr>
                                <td colSpan={4}>
                                  No reviews submitted yet.
                                </td>
                              </tr>
                            )}
                          </tbody>
                        </table>
                      </div>

                      <button
                        className="admin-text-button"
                        onClick={() => navigate("reviews")}
                      >
                        View all reviews <ArrowRight size={14} />
                      </button>
                    </section>
                  </div>
                </>
              )}

              {/* MANAGE USERS */}
              {section === "users" && (
                <section className="panel admin-section monitor-panel">
                  <div className="panelhead">
                    <b><Users /> Registered accounts</b>
                    <span>{users.length} USERS</span>
                  </div>

                  <div className="admin-table-wrap" tabIndex={0} role="region" aria-label="Scrollable users list">
                    <table className="admin-table">
                      <thead>
                        <tr>
                          <th>USER</th>
                          <th>EMAIL</th>
                          <th>ROLE</th>
                          <th>STATUS</th>
                          <th>JOINED</th>
                          <th>ACTIONS</th>
                        </tr>
                      </thead>

                      <tbody>
                        {users.map(target => (
                          <tr key={target.id}>
                            <td><b>{target.name}</b></td>
                            <td>{target.email}</td>
                            <td>
                              <span className="admin-role">
                                {target.role}
                              </span>
                            </td>
                            <td>
                              <span
                                className={
                                  Number(target.is_active)
                                    ? "admin-status active-status"
                                    : "admin-status inactive-status"
                                }
                              >
                                {Number(target.is_active)
                                  ? "Active"
                                  : "Inactive"}
                              </span>
                            </td>
                            <td>
                              {target.created_at
                                ? new Date(
                                    target.created_at
                                  ).toLocaleDateString()
                                : "—"}
                            </td>
                            <td>
                              <div className="admin-actions">
                                <button
                                  onClick={() =>
                                    openUserAnalytics(target)
                                  }
                                >
                                  Analytics
                                </button>

                                {target.id !== user.id && (
                                  <button
                                    disabled={
                                      actionLoading === target.id
                                    }
                                    onClick={() =>
                                      toggleUserStatus(target)
                                    }
                                  >
                                    {actionLoading === target.id
                                      ? "Updating..."
                                      : Number(target.is_active)
                                        ? "Deactivate"
                                        : "Activate"}
                                  </button>
                                )}
                              </div>
                            </td>
                          </tr>
                        ))}

                        {!users.length && (
                          <tr>
                            <td colSpan={6}>
                              No registered users found.
                            </td>
                          </tr>
                        )}
                      </tbody>
                    </table>
                  </div>
                </section>
              )}

              {/* INDIVIDUAL USER ANALYTICS */}
              {section === "user-analytics" && (
                <section className="panel admin-section">
                  <div className="panelhead">
                    <b><Activity /> Individual user analytics</b>
                    <span>USER PERFORMANCE</span>
                  </div>

                  {!selectedUser ? (
                    <div className="empty">
                      <div><Users /></div>
                      <h3>Select a user</h3>
                      <p>
                        Open Manage Users and select Analytics on an account.
                      </p>

                      <button
                        className="admin-small-button"
                        onClick={() => navigate("users")}
                      >
                        Manage users
                      </button>
                    </div>
                  ) : !userAnalytics ? (
                    <div className="admin-loading">
                      <Loader2 className="spin" />
                      <p>Loading user analytics...</p>
                    </div>
                  ) : (
                    <>
                      <div className="admin-user-heading">
                        <div className="avatar">
                          {getUserInitial(userAnalytics.user)}
                        </div>

                        <div>
                          <h3>{userAnalytics.user.name}</h3>
                          <p>{userAnalytics.user.email}</p>
                        </div>
                      </div>

                      <div className="stats admin-stats">
                        <div>
                          <small>TOTAL REVIEWS</small>
                          <b>{userAnalytics.total_reviews ?? 0}</b>
                          <span>Submitted reviews</span>
                        </div>

                        <div>
                          <small>AVERAGE QUALITY</small>
                          <b>
                            {Number(
                              userAnalytics.average_quality ?? 0
                            ).toFixed(2)}
                          </b>
                          <span>Out of 100</span>
                        </div>

                        <div>
                          <small>ACTIVE STATUS</small>
                          <b>
                            {Number(userAnalytics.user.is_active)
                              ? "Active"
                              : "Inactive"}
                          </b>
                          <span>Account status</span>
                        </div>

                        <div>
                          <small>ROLE</small>
                          <b>{userAnalytics.user.role}</b>
                          <span>Account permission</span>
                        </div>
                      </div>

                      <div className="admin-table-wrap">
                        <table className="admin-table">
                          <thead>
                            <tr>
                              <th>FILE</th>
                              <th>LANGUAGE</th>
                              <th>QUALITY</th>
                              <th>DATE</th>
                            </tr>
                          </thead>

                          <tbody>
                            {(userAnalytics.reviews || []).map(
                              (item: any) => (
                                <tr key={item.id}>
                                  <td>{item.filename}</td>
                                  <td>{item.language}</td>
                                  <td>{item.quality_score}/100</td>
                                  <td>
                                    {new Date(
                                      item.created_at
                                    ).toLocaleString()}
                                  </td>
                                </tr>
                              )
                            )}

                            {!userAnalytics.reviews?.length && (
                              <tr>
                                <td colSpan={4}>
                                  This user has no reviews yet.
                                </td>
                              </tr>
                            )}
                          </tbody>
                        </table>
                      </div>

                      <button
                        className="admin-text-button"
                        onClick={() => navigate("users")}
                      >
                        ← Back to Manage Users
                      </button>
                    </>
                  )}
                </section>
              )}

              {/* REVIEW MONITORING */}
              {section === "reviews" && (
                selectedReview ? <SavedReviewDetails
                  reviewId={selectedReview}
                  admin
                  onBack={() => setSelectedReview(null)}
                  onLogout={onLogout}
                /> : <>
                  <div className="stats admin-stats">
                    <div>
                      <small>TOTAL SUBMISSIONS</small>
                      <b>{stats?.total_reviews ?? 0}</b>
                      <span>Platform-wide reviews</span>
                    </div>

                    <div>
                      <small>SHOWING</small>
                      <b>{filteredReviews.length}</b>
                      <span>Current results</span>
                    </div>

                    <div>
                      <small>ACTIVE USERS</small>
                      <b>{stats?.active_users ?? 0}</b>
                      <span>Enabled accounts</span>
                    </div>

                    <div>
                      <small>LAST 7 DAYS</small>
                      <b>{stats?.reviews_last_7_days ?? 0}</b>
                      <span>Recent submissions</span>
                    </div>
                  </div>

                  <section className="panel admin-section monitor-panel">
                    <div className="panelhead">
                      <b><History /> All code reviews</b>
                      <span>PLATFORM MONITORING</span>
                    </div>

                    <div className="admin-filterbar">
                      <label>Programming language</label>

                      <select
                        value={languageFilter}
                        onChange={e =>
                          setLanguageFilter(e.target.value)
                        }
                      >
                        <option value="all">All languages</option>
                        <option value="python">Python</option>
                        <option value="javascript">JavaScript</option>
                        <option value="typescript">TypeScript</option>
                        <option value="java">Java</option>
                      </select>
                    </div>

                    <div className="admin-table-wrap" tabIndex={0} role="region" aria-label="Scrollable review monitoring">
                      <table className="admin-table">
                        <thead>
                          <tr>
                            <th>USER</th>
                            <th>FILE</th>
                            <th>LANGUAGE</th>
                            <th>QUALITY</th>
                            <th>FINDINGS</th>
                            <th>DATE</th>
                            <th>ACTION</th>
                          </tr>
                        </thead>

                        <tbody>
                          {filteredReviews.map(review => (
                            <tr key={review.id}>
                              <td>
                                <b>{review.user_name}</b>
                                <small className="admin-subtext">
                                  {review.user_email || "Legacy record"}
                                </small>
                              </td>

                              <td>{review.filename}</td>
                              <td>{review.language}</td>
                              <td>{review.quality_score}/100</td>
                              <td>{review.total_findings ?? "—"}</td>

                              <td>
                                {new Date(
                                  review.created_at
                                ).toLocaleString()}
                              </td>

                              <td>
                                <button
                                  className="admin-small-button"
                                  onClick={() => openReview(review.id)}
                                >
                                  Inspect
                                </button>
                              </td>
                            </tr>
                          ))}

                          {!filteredReviews.length && (
                            <tr>
                              <td colSpan={7}>
                                No matching reviews found.
                              </td>
                            </tr>
                          )}
                        </tbody>
                      </table>
                    </div>
                  </section>

                </>
              )}

              {/* SYSTEM SETTINGS */}
              {section === "settings" && (
                <SystemSettingsPanel onLogout={onLogout} />
              )}
            </>
          )}

          <footer>
            CodeGuard AI · Secure administration workspace
          </footer>
        </div>
      </main>
    </div>
  );
}

export default App;
