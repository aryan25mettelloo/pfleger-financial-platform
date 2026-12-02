import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  ArrowDownToLine,
  ArrowUpRight,
  BadgeIndianRupee,
  Bell,
  Boxes,
  Check,
  ChevronDown,
  CircleHelp,
  Clock3,
  FileSpreadsheet,
  LayoutDashboard,
  LockKeyhole,
  LogOut,
  Menu,
  PackageOpen,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
  Upload,
  X,
} from "lucide-react";
import {
  approveImport,
  getDashboard,
  getImports,
  getMe,
  login,
  uploadImport,
} from "./api";
import type { DatasetType, DashboardData, ImportBatch, User } from "./api";

type View = "overview" | "imports";

const money = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 0,
});
const dateToday = new Date();
const defaultStart = `${dateToday.getFullYear()}-01-01`;
const defaultEnd = dateToday.toISOString().slice(0, 10);

function App() {
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [view, setView] = useState<View>("overview");
  const [mobileNav, setMobileNav] = useState(false);
  const [authError, setAuthError] = useState("");

  const signOut = () => {
    setToken(null);
    setUser(null);
    setView("overview");
  };

  const handleLogin = async (username: string, password: string) => {
    setAuthError("");
    try {
      const newToken = await login(username, password);
      const currentUser = await getMe(newToken);
      setToken(newToken);
      setUser(currentUser);
    } catch (error) {
      setAuthError(error instanceof Error ? error.message : "Unable to sign in");
    }
  };

  if (!token || !user) {
    return <LoginScreen onLogin={handleLogin} error={authError} />;
  }
  if (user.role === "regular_employee") {
    return <EmployeeAccessNotice username={user.username} onSignOut={signOut} />;
  }

  const roleLabel = user.role.replaceAll("_", " ");

  return (
    <div className="app-shell">
      {mobileNav && <button className="nav-scrim" aria-label="Close navigation" onClick={() => setMobileNav(false)} />}
      <aside className={`sidebar ${mobileNav ? "sidebar-open" : ""}`}>
        <div className="brand">
          <div className="brand-mark">P</div>
          <div>
            <div className="brand-name">Pfleger</div>
            <div className="brand-caption">FINANCIAL WORKSPACE</div>
          </div>
          <button className="icon-button mobile-close" onClick={() => setMobileNav(false)} aria-label="Close menu"><X size={18} /></button>
        </div>
        <div className="company-switcher">
          <div className="company-avatar">PH</div>
          <div className="company-copy"><strong>Pfleger Healthcare</strong><span>Private workspace</span></div>
          <ChevronDown size={15} className="muted-icon" />
        </div>
        <div className="nav-section-label">WORKSPACE</div>
        <nav className="main-nav">
          <button className={`nav-link ${view === "overview" ? "active" : ""}`} onClick={() => { setView("overview"); setMobileNav(false); }}>
            <LayoutDashboard size={18} /> Overview
          </button>
          <button className={`nav-link ${view === "imports" ? "active" : ""}`} onClick={() => { setView("imports"); setMobileNav(false); }}>
            <FileSpreadsheet size={18} /> Data imports
            <span className="nav-count">01</span>
          </button>
        </nav>
        <div className="nav-section-label nav-label-spaced">PLATFORM</div>
        <div className="platform-note">
          <ShieldCheck size={17} />
          <div><strong>Private by design</strong><span>Only approved imports reach the dashboard.</span></div>
        </div>
        <div className="sidebar-bottom">
          <div className="connection-status"><span className="status-dot" /> Local workspace</div>
          <div className="profile-row">
            <div className="profile-avatar">{user.username.slice(0, 1).toUpperCase()}</div>
            <div className="profile-copy"><strong>{user.username}</strong><span>{roleLabel}</span></div>
            <button className="icon-button logout-button" onClick={signOut} title="Sign out" aria-label="Sign out"><LogOut size={17} /></button>
          </div>
        </div>
      </aside>
      <main className="main-content">
        <header className="topbar">
          <button className="icon-button mobile-menu" onClick={() => setMobileNav(true)} aria-label="Open menu"><Menu size={20} /></button>
          <div className="breadcrumbs"><span>Workspace</span><span className="crumb-slash">/</span><strong>{view === "overview" ? "Overview" : "Data imports"}</strong></div>
          <div className="topbar-actions">
            <span className="secure-label"><LockKeyhole size={13} /> Secure session</span>
            <button className="icon-button notification-button" aria-label="Notifications"><Bell size={18} /><i /></button>
            <div className="topbar-avatar">{user.username.slice(0, 1).toUpperCase()}</div>
          </div>
        </header>
        {view === "overview" ? (
          <Dashboard token={token} role={user.role} goToImports={() => setView("imports")} />
        ) : (
          <ImportsView token={token} role={user.role} />
        )}
        <footer className="app-footer">
          <span>PFLEGER HEALTHCARE · FINANCIAL WORKSPACE</span>
          <span><ShieldCheck size={13} /> Private data environment</span>
        </footer>
      </main>
    </div>
  );
}

function LoginScreen({ onLogin, error }: { onLogin: (username: string, password: string) => Promise<void>; error: string }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSubmitting(true);
    await onLogin(username, password);
    setSubmitting(false);
  };

  return (
    <div className="login-page">
      <div className="login-decoration decoration-one" />
      <div className="login-decoration decoration-two" />
      <div className="login-brand"><div className="brand-mark">P</div><span>PFLEGER <b>FINANCIAL WORKSPACE</b></span></div>
      <div className="login-card">
        <div className="login-emblem"><LockKeyhole size={21} /></div>
        <div className="eyebrow">PRIVATE COMPANY PORTAL</div>
        <h1>Welcome back</h1>
        <p>Sign in to your secure financial workspace.</p>
        <form onSubmit={submit} className="login-form">
          <label htmlFor="username">Username</label>
          <input id="username" autoComplete="username" value={username} onChange={(event) => setUsername(event.target.value)} placeholder="Enter your username" required />
          <label htmlFor="password">Password</label>
          <input id="password" type="password" autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Enter your password" required />
          {error && <div className="error-banner" role="alert">{error}</div>}
          <button className="primary-button login-submit" disabled={submitting}>{submitting ? "Signing in..." : "Sign in securely"} <ArrowUpRight size={17} /></button>
        </form>
        <div className="login-security"><ShieldCheck size={15} /> Access is managed by your company administrator</div>
      </div>
      <div className="login-footer">Financial figures are shown only after source data is reviewed and approved.</div>
    </div>
  );
}

function EmployeeAccessNotice({ username, onSignOut }: { username: string; onSignOut: () => void }) {
  return (
    <div className="login-page">
      <div className="login-card">
        <div className="login-emblem"><ShieldCheck size={21} /></div>
        <div className="eyebrow">EMPLOYEE ACCESS</div>
        <h1>Welcome, {username}</h1>
        <p>The employee submission portal is planned for a later project phase. Your account cannot view company-wide financial data.</p>
        <button className="secondary-button login-submit" onClick={onSignOut}><LogOut size={15} /> Sign out</button>
      </div>
    </div>
  );
}

function Dashboard({ token, role, goToImports }: { token: string; role: User["role"]; goToImports: () => void }) {
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [start, setStart] = useState(defaultStart);
  const [end, setEnd] = useState(defaultEnd);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setData(await getDashboard(token, start, end));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to load financial summary");
    } finally {
      setLoading(false);
    }
  }, [token, start, end]);

  useEffect(() => { void refresh(); }, [refresh]);

  const chartData = useMemo(() => (data?.monthly_sales || []).map((item) => ({
    ...item,
    amount: Number(item.amount),
    label: new Date(`${item.month}-01T00:00:00`).toLocaleDateString("en", { month: "short", year: "2-digit" }),
  })), [data]);

  return (
    <div className="page-wrap">
      <div className="page-heading">
        <div><div className="eyebrow">FINANCIAL OVERVIEW</div><h1>Good {timeGreeting()}, {role === "administrator" ? "Administrator" : "there"} <span className="wave">✦</span></h1><p>A clear view of verified financial activity across your business.</p></div>
        <div className="heading-actions">
          <button className="secondary-button" onClick={() => void refresh()} disabled={loading}><RefreshCw size={15} className={loading ? "spin" : ""} /> Refresh</button>
          <button className="primary-button" onClick={goToImports}><Plus size={17} /> Import data</button>
        </div>
      </div>
      <div className="filter-bar">
        <div className="period-label"><Activity size={16} /><span>Reporting period</span></div>
        <div className="date-inputs"><label>From <input type="date" value={start} max={end} onChange={(event) => setStart(event.target.value)} /></label><span className="date-separator">—</span><label>To <input type="date" value={end} min={start} max={defaultEnd} onChange={(event) => setEnd(event.target.value)} /></label></div>
        <span className="verified-tag"><span /> Approved data only</span>
      </div>
      {error && <div className="error-banner page-error" role="alert">{error}</div>}
      <div className="kpi-grid">
        <MetricCard title="Sales total" value={data ? money.format(Number(data.sales_total)) : "—"} icon={<ArrowUpRight size={18} />} accent="mint" note="Approved source amounts" loading={loading} />
        <MetricCard title="Net sales" value={data ? money.format(Number(data.net_sales)) : "—"} icon={<BadgeIndianRupee size={18} />} accent="blue" note="Sales less imported returns" loading={loading} />
        <MetricCard title="Purchases" value={data ? money.format(Number(data.purchases_total)) : "—"} icon={<PackageOpen size={18} />} accent="violet" note="Approved purchase imports" loading={loading} />
        <MetricCard title="Pending review" value={data ? String(data.pending_import_count).padStart(2, "0") : "—"} icon={<Clock3 size={18} />} accent="amber" note="Imports awaiting approval" loading={loading} />
      </div>
      <div className="dashboard-grid">
        <section className="panel sales-panel">
          <div className="panel-heading">
            <div><h2>Sales performance</h2><p>Monthly sales from approved source files</p></div>
            <div className="chart-legend"><span /> Sales</div>
          </div>
          {loading ? <div className="chart-loading">Loading verified figures...</div> : chartData.length ? (
            <div className="chart-box"><SalesChart data={chartData} /></div>
          ) : <EmptyChart onImport={goToImports} />}
          <div className="chart-footnote"><ShieldCheck size={14} /> Source values are shown as reported; no margin or tax assumptions applied.</div>
        </section>
        <section className="panel review-panel">
          <div className="panel-heading"><div><h2>Data quality</h2><p>Review status and source coverage</p></div><div className="quality-icon"><ShieldCheck size={18} /></div></div>
          <div className="quality-summary"><strong>{data?.approved_import_count ?? "—"}</strong><span>approved import batches</span></div>
          <div className="quality-row"><div className="quality-label"><span className="quality-dot green" /> Approved batches</div><strong>{data?.approved_import_count ?? "—"}</strong></div>
          <div className="quality-row"><div className="quality-label"><span className="quality-dot orange" /> Awaiting review</div><strong>{data?.pending_import_count ?? "—"}</strong></div>
          <button className="text-button" onClick={goToImports}>Review imported data <ArrowUpRight size={15} /></button>
          {role !== "administrator" && <div className="approval-hint"><LockKeyhole size={13} /> Only an administrator can approve imports.</div>}
        </section>
      </div>
      <section className="panel limitations-panel">
        <div className="limitations-icon"><CircleHelp size={18} /></div>
        <div className="limitations-copy"><h2>Additional financial metrics are not available yet</h2><p>We will only display balances when their source data and validation workflow are implemented.</p>
          <div className="unavailable-list">{(data?.unavailable_metrics || []).map((metric) => <span key={metric}><X size={12} />{metric.split(" (")[0]}</span>)}</div>
        </div>
        <div className="limitations-watermark"><Boxes size={64} /></div>
      </section>
    </div>
  );
}

function SalesChart({ data }: { data: Array<{ month: string; amount: number; label: string }> }) {
  const width = 760;
  const height = 190;
  const left = 55;
  const right = 12;
  const top = 12;
  const bottom = 31;
  const plotWidth = width - left - right;
  const plotHeight = height - top - bottom;
  const maximum = Math.max(1, ...data.map((point) => point.amount));
  const minimum = Math.min(0, ...data.map((point) => point.amount));
  const range = maximum - minimum;
  const baseline = top + (maximum / range) * plotHeight;
  const points = data.map((point, index) => ({
    ...point,
    x: data.length === 1 ? left + plotWidth / 2 : left + (plotWidth * index) / (data.length - 1),
    y: top + ((maximum - point.amount) / range) * plotHeight,
  }));
  const line = points.map((point, index) => `${index === 0 ? "M" : "L"} ${point.x} ${point.y}`).join(" ");
  const area = `${line} L ${points[points.length - 1].x} ${baseline} L ${points[0].x} ${baseline} Z`;
  const axisLabel = (value: number) => {
    const sign = value < 0 ? "-₹" : "₹";
    const amount = Math.abs(value);
    if (amount >= 100000) return `${sign}${(amount / 100000).toFixed(1)}L`;
    if (amount >= 1000) return `${sign}${(amount / 1000).toFixed(0)}k`;
    return `${sign}${Math.round(amount)}`;
  };
  return (
    <svg className="sales-svg" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Monthly sales from approved imports">
      <defs><linearGradient id="salesFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#0d9c78" stopOpacity=".19" /><stop offset="100%" stopColor="#0d9c78" stopOpacity="0" /></linearGradient></defs>
      {[0, 1, 2, 3, 4].map((step) => {
        const y = top + (plotHeight * step) / 4;
        const value = maximum - (range * step) / 4;
        return <g key={step}><line x1={left} x2={width - right} y1={y} y2={y} stroke="#edf0f3" /><text x={left - 8} y={y + 3} textAnchor="end" fill="#9199a5" fontSize="10">{axisLabel(value)}</text></g>;
      })}
      <path d={area} fill="url(#salesFill)" />
      <path d={line} fill="none" stroke="#0d9c78" strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" />
      {points.map((point) => <g key={point.month}><circle cx={point.x} cy={point.y} r="4" fill="#0d9c78" stroke="#fff" strokeWidth="2"><title>{`${point.label}: ${money.format(point.amount)}`}</title></circle><text x={point.x} y={height - 7} textAnchor="middle" fill="#9199a5" fontSize="10">{point.label}</text></g>)}
    </svg>
  );
}

function MetricCard({ title, value, icon, accent, note, loading }: { title: string; value: string; icon: React.ReactNode; accent: string; note: string; loading: boolean }) {
  return <div className="metric-card"><div className="metric-top"><span>{title}</span><div className={`metric-icon ${accent}`}>{icon}</div></div><div className={`metric-value ${loading ? "skeleton" : ""}`}>{loading ? "\u00a0" : value}</div><div className="metric-note">{note}</div></div>;
}

function EmptyChart({ onImport }: { onImport: () => void }) {
  return <div className="empty-chart"><div className="empty-chart-icon"><Activity size={21} /></div><strong>No approved sales data for this period</strong><span>Upload a report, then have an administrator approve it.</span><button className="text-button" onClick={onImport}>Go to data imports <ArrowUpRight size={15} /></button></div>;
}

function ImportsView({ token, role }: { token: string; role: User["role"] }) {
  const [batches, setBatches] = useState<ImportBatch[]>([]);
  const [dataset, setDataset] = useState<DatasetType>("sales");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [query, setQuery] = useState("");

  const refresh = useCallback(async () => {
    try {
      setBatches(await getImports(token));
      setError("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to load imports");
    }
  }, [token]);
  useEffect(() => { void refresh(); }, [refresh]);

  const submitUpload = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!file) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const result = await uploadImport(token, dataset, file);
      const warnings = result.validation_errors
        .map((item) => item.message)
        .filter((message): message is string => typeof message === "string");
      const excludedNote = result.excluded_count
        ? ` ${result.excluded_count} row(s) were excluded. ${warnings.join(" ")}`
        : "";
      setMessage(`${result.inserted_count} row(s) imported for review; ${result.duplicate_count} duplicate(s) skipped.${excludedNote}`);
      setFile(null);
      const input = document.getElementById("report-file") as HTMLInputElement | null;
      if (input) input.value = "";
      await refresh();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Upload failed");
    } finally {
      setBusy(false);
    }
  };

  const handleFileDrop = (event: React.DragEvent<HTMLLabelElement>) => {
    event.preventDefault();
    const droppedFile = event.dataTransfer.files.item(0);
    if (droppedFile) setFile(droppedFile);
  };

  const handleApprove = async (id: number) => {
    setBusy(true);
    setError("");
    try {
      await approveImport(token, id);
      setMessage("Import approved and included in verified dashboard totals.");
      await refresh();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Approval failed");
    } finally {
      setBusy(false);
    }
  };

  const shownBatches = batches.filter((batch) => `${batch.source_filename} ${batch.dataset_type} ${batch.status}`.toLowerCase().includes(query.toLowerCase()));
  return (
    <div className="page-wrap imports-page">
      <div className="page-heading">
        <div><div className="eyebrow">SOURCE DATA</div><h1>Data imports</h1><p>Bring in Marg ERP exports. Nothing affects financial totals until approved.</p></div>
        <button className="secondary-button" onClick={() => void refresh()} disabled={busy}><RefreshCw size={15} /> Refresh list</button>
      </div>
      {(error || message) && <div className={`${error ? "error-banner" : "success-banner"} page-error`} role={error ? "alert" : "status"}>{error || message}<button className="icon-button" onClick={() => { setError(""); setMessage(""); }} aria-label="Dismiss"><X size={15} /></button></div>}
      <div className="import-layout">
        <section className="panel upload-panel">
          <div className="panel-heading"><div><h2>Upload a report</h2><p>CSV or Excel workbook from Marg ERP</p></div><div className="upload-title-icon"><Upload size={19} /></div></div>
          <form onSubmit={submitUpload}>
            <label className="field-label" htmlFor="dataset-type">Report type</label>
            <select id="dataset-type" value={dataset} onChange={(event) => setDataset(event.target.value as DatasetType)}>
              <option value="sales">Sales</option><option value="purchases">Purchases</option><option value="sales_returns">Sales returns</option><option value="purchase_returns">Purchase returns</option>
            </select>
            <label
              className={`drop-zone ${file ? "file-selected" : ""}`}
              htmlFor="report-file"
              onDragOver={(event) => event.preventDefault()}
              onDrop={handleFileDrop}
            >
                <input id="report-file" type="file" accept=".csv,.xlsx,.xlsm" onChange={(event) => setFile(event.target.files?.[0] || null)} />
              <div className="drop-icon">{file ? <Check size={20} /> : <ArrowDownToLine size={20} />}</div>
              <strong>{file ? file.name : "Choose a file or drag it here"}</strong>
              <span>{file ? `${(file.size / 1024).toFixed(0)} KB · Ready to upload` : "CSV, XLSX or XLSM · up to 15 MB"}</span>
            </label>
            <div className="upload-privacy"><ShieldCheck size={14} /> Files are processed privately and not stored as raw uploads.</div>
            <button className="primary-button upload-submit" disabled={!file || busy}>{busy ? <><RefreshCw size={15} className="spin" /> Processing...</> : <><Upload size={16} /> Validate &amp; import</>}</button>
          </form>
          <div className="mapping-hint"><CircleHelp size={15} /><span>We detect common date, invoice, customer, product, quantity, tax, amount and HQ columns. Dates and amounts are required.</span></div>
        </section>
        <section className="panel workflow-panel">
          <div className="panel-heading"><div><h2>Review workflow</h2><p>Controls that protect the integrity of totals</p></div></div>
          <div className="workflow-step"><div className="step-number">01</div><div><strong>Upload &amp; validate</strong><p>Required columns and each transaction row are checked.</p></div><span className="step-check"><Check size={14} /></span></div>
          <div className="workflow-line" />
          <div className="workflow-step"><div className="step-number">02</div><div><strong>Deduplicate</strong><p>Repeated transaction rows are skipped on future uploads.</p></div><span className="step-check"><Check size={14} /></span></div>
          <div className="workflow-line" />
          <div className="workflow-step"><div className="step-number pending-step">03</div><div><strong>Admin approval</strong><p>Only approved batches become dashboard figures.</p></div><span className="pending-pill">REVIEW</span></div>
          <div className="workflow-callout"><LockKeyhole size={15} /><span>Financial imports are never auto-approved.</span></div>
        </section>
      </div>
      <section className="panel imports-table-panel">
        <div className="table-heading">
          <div><h2>Import history</h2><p>{batches.length} batch{batches.length === 1 ? "" : "es"} recorded</p></div>
          <div className="table-search"><Search size={16} /><input placeholder="Search reports..." value={query} onChange={(event) => setQuery(event.target.value)} /></div>
        </div>
        <div className="table-scroll"><table><thead><tr><th>FILE NAME</th><th>TYPE</th><th>UPLOADED</th><th>ROWS</th><th>STATUS</th><th /></tr></thead>
          <tbody>{shownBatches.map((batch) => <tr key={batch.id}>
            <td><div className="file-name-cell"><div className="file-type-icon"><FileSpreadsheet size={16} /></div><div><strong>{batch.source_filename}</strong><span>Uploaded by {batch.uploaded_by}</span><span className="mapping-preview">{Object.entries(batch.column_mapping || {}).map(([field, source]) => `${field.replaceAll("_", " ")} ← ${source}`).join(" · ")}</span>{batch.validation_errors.map((warning, index) => typeof warning.message === "string" && <span className="import-warning" key={index}>{warning.message}</span>)}</div></div></td>
            <td><span className="dataset-pill">{batch.dataset_type.replaceAll("_", " ")}</span></td>
            <td>{new Date(batch.uploaded_at).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" })}</td>
            <td><strong>{batch.inserted_count}</strong><span className="muted-inline"> / {batch.row_count}</span>{batch.duplicate_count > 0 && <span className="duplicate-note">{batch.duplicate_count} dup.</span>}{batch.excluded_count > 0 && <span className="duplicate-note">{batch.excluded_count} excluded</span>}</td>
            <td><StatusBadge status={batch.status} /></td>
            <td className="table-action-cell">{batch.status === "pending_review" && role === "administrator" ? <button className="approve-button" disabled={busy} onClick={() => void handleApprove(batch.id)}><Check size={14} /> Approve</button> : batch.status === "approved" ? <span className="approved-by">By {batch.approved_by}</span> : <span className="muted-dash">—</span>}</td>
          </tr>)}
          {!shownBatches.length && <tr><td colSpan={6}><div className="table-empty"><FileSpreadsheet size={22} /><strong>No imports found</strong><span>Upload a Marg report to get started.</span></div></td></tr>}
          </tbody></table></div>
      </section>
      <div className="synthetic-note"><CircleHelp size={16} /><span><strong>Safe to test:</strong> use <code>samples/marg_sales_synthetic.csv</code>. It contains synthetic example entries only, not company financial figures.</span></div>
    </div>
  );
}

function StatusBadge({ status }: { status: ImportBatch["status"] }) {
  const label = status === "pending_review" ? "Pending review" : status === "approved" ? "Approved" : "Rejected";
  return <span className={`status-badge ${status}`}><i />{label}</span>;
}

function timeGreeting() {
  const hour = new Date().getHours();
  if (hour < 12) return "morning";
  if (hour < 17) return "afternoon";
  return "evening";
}

export default App;
