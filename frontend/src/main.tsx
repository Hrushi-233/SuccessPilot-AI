import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  Routes,
  Route,
  NavLink,
  Link,
  useLocation,
} from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  Activity,
  BookOpen,
  CheckCheck,
  ChevronLeft,
  ChevronRight,
  FlaskConical,
  LayoutDashboard,
  LogOut,
  Mail,
  Menu,
  Settings,
  ShieldAlert,
  Sparkles,
  Users,
  Navigation,
} from "lucide-react";
import { auth, request, useData } from "./api";
import { Button } from "./components/ui/button";
import Overview from "./Overview";
import {
  CustomerPage,
  Detail,
  Copilot,
  Review,
  Knowledge,
  EvaluationLab,
  ActivityLog,
  Preferences,
} from "./pages";
import "./style.css";
document.body.classList.toggle(
  "compact",
  localStorage.getItem("compact") === "yes",
);
const cache = new QueryClient();
const groups = [
  [
    "Workspace",
    [
      ["/", "Overview", LayoutDashboard],
      ["/customers", "Customers", Users],
      ["/copilot", "AI Copilot", Sparkles],
      ["/risk", "Risk Center", ShieldAlert],
    ],
  ],
  [
    "Operations",
    [
      ["/outreach", "Outreach", Mail],
      ["/approvals", "Approvals", CheckCheck],
      ["/knowledge", "Knowledge Base", BookOpen],
    ],
  ],
  [
    "Platform",
    [
      ["/evaluations", "Evaluation Lab", FlaskConical],
      ["/activity", "Activity Logs", Activity],
      ["/settings", "Settings & feedback", Settings],
    ],
  ],
] as const;
function Brand() {
  return (
    <div className="brand">
      <span>
        <Navigation size={23} fill="currentColor" />
      </span>
      SuccessPilot <sup>AI</sup>
    </div>
  );
}
function Login({ done }: { done: () => void }) {
  const [join, setJoin] = useState(false);
  const [err, setErr] = useState(""),
    [busy, setBusy] = useState(false);
  return (
    <main className="login">
      <section className="login-art">
        <Brand />
        <div>
          <small>CUSTOMER SUCCESS WORKSPACE</small>
          <h1>
            See risk early.
            <br />
            Act with evidence.
          </h1>
          <p>
            Identify customer risks. Automate decisions. Improve customer
            retention.
          </p>
        </div>
        <div className="orbital" aria-hidden="true">
          <i />
          <i />
          <i />
        </div>
      </section>
      <section className="login-form">
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            setBusy(true);
            setErr("");
            const f = new FormData(e.currentTarget);
            try {
              const r = await request(join ? "join" : "login", "POST", Object.fromEntries(f));
              auth(r.token);
              done();
            } catch (e) {
              setErr((e as Error).message);
            } finally {
              setBusy(false);
            }
          }}
        >
          <small>{join ? "VIEWER INVITATION" : "SECURE SIGN IN"}</small>
          <h1>{join ? "Join workspace" : "Welcome back"}</h1>
          <p>{join ? "Ask your manager for a code. Use the account name they assigned for future sign-ins." : "Sign in to your SuccessPilot workspace."}</p>
          {join ? <label key="invite">Invitation code
            <input required name="code" autoComplete="off" />
          </label> : <label key="login">
            Account name
            <input required name="name" autoComplete="username" autoFocus />
          </label>}
          <label key={String(join)}>
            {join ? "New password (12–72 UTF-8 bytes)" : "Password"}
            <input
              required
              name="password"
              type="password"
              autoComplete={join ? "new-password" : "current-password"}
            />
          </label>
          <Button disabled={busy}>
            {busy ? "Please wait…" : join ? "Create viewer account" : "Sign in"} <ChevronRight size={16} />
          </Button>
          <button type="button" disabled={busy} onClick={() => {setErr(""); setJoin(!join);}}>
            {join ? "Back to sign in" : "New here? Join with an invitation"}
          </button>
          {err && <p role="alert">{err}</p>}
        </form>
      </section>
    </main>
  );
}
function Workspace({ exit }: { exit: () => void }) {
  const me = useData("me");
  const [collapsed, setCollapsed] = useState(false);
  const loc = useLocation();
  const current = groups
    .flatMap((g) => [...g[1]])
    .filter((x) =>
      x[0] === "/" ? loc.pathname === "/" : loc.pathname.startsWith(x[0]),
    )[0];
  return (
    <div className={"workspace " + (collapsed ? "collapsed" : "")}>
      <aside>
        <Brand />
        <button
          className="nav-toggle"
          onClick={() => setCollapsed(!collapsed)}
          aria-label="Toggle navigation"
        >
          {collapsed ? <Menu size={16} /> : <ChevronLeft size={16} />}
        </button>
        <nav>
          {groups.map(([group, items]) => (
            <section key={group}>
              <small>{group}</small>
              {items
                .filter(
                  ([url]) =>
                    me.data?.role !== "viewer" ||
                    !["/approvals", "/outreach"].includes(url),
                )
                .map(([url, label, Icon]) => (
                  <NavLink end={url === "/"} key={url} to={url} title={label}>
                    <Icon size={18} />
                    <span>{label}</span>
                  </NavLink>
                ))}
            </section>
          ))}
        </nav>
        <footer>
          <div className="profile">
            {me.data?.name?.[0]?.toUpperCase() || "·"}
          </div>
          <div>
            {me.data?.name}
            <em>{me.data?.role}</em>
          </div>
          <button
            title="Sign out"
            aria-label="Sign out"
            onClick={async () => {
              try {
                await request("logout", "POST");
                exit();
                } catch {
                  window.alert("Could not sign out. Check your connection and retry.");
              }
            }}
          >
            <LogOut size={16} />
          </button>
        </footer>
      </aside>
      <main className="main">
        <div className="topbar">
          <span>
            Workspace <ChevronRight size={13} />{" "}
            <b>{current?.[1] || "Customer details"}</b>
          </span>
          <Link to="/settings" className="mode">
            <i />
            {me.data?.mode === "live" ? "Live Claude" : "Mock AI"}
          </Link>
        </div>
        <article>
          <Routes>
            <Route path="/" element={<Overview />} />
            <Route path="/customers" element={<CustomerPage />} />
            <Route path="/customers/:id" element={<Detail />} />
            <Route path="/risk" element={<CustomerPage risk />} />
            <Route path="/copilot" element={<Copilot />} />
            <Route path="/approvals" element={<Review />} />
            <Route path="/outreach" element={<Review outreach />} />
            <Route path="/knowledge" element={<Knowledge />} />
            <Route path="/evaluations" element={<EvaluationLab />} />
            <Route path="/activity" element={<ActivityLog />} />
            <Route path="/settings" element={<Preferences />} />
            <Route path="*" element={<Link to="/">Return to overview</Link>} />
          </Routes>
        </article>
      </main>
    </div>
  );
}
function App() {
  const [signed, setSigned] = useState<boolean | null>(null);
  function exit() {
    auth("");
    cache.clear();
    setSigned(false);
  }
  useEffect(() => {
    window.addEventListener("signed-out", exit);
    request("session", "POST").then((r) => {
      auth(r.token);
      setSigned(true);
    }).catch(() => setSigned(false));
    return () => window.removeEventListener("signed-out", exit);
  }, []);
  if (signed === null) return <main role="status">Checking session…</main>;
  return signed ? (
    <Workspace exit={exit} />
  ) : (
    <Login done={() => setSigned(true)} />
  );
}
createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={cache}>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </QueryClientProvider>,
);
