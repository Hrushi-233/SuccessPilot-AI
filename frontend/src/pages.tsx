import { AccountActivity } from "./AccountActivity";
import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import {
  ArrowRight,
  BookOpen,
  CalendarDays,
  FileText,
  Plus,
  Search,
  Send,
  Sparkles,
} from "lucide-react";
import {
  BarChart,
  Bar,
  ResponsiveContainer,
  XAxis,
  YAxis,
  Tooltip,
} from "recharts";
import { useAction, useData, fileData, money, token } from "./api";
import { Accounts, Badge, Notice, Panel, State, Title } from "./ui";
import { Button } from "./components/ui/button";
import { Trend } from "./Overview";

function CustomerForm({
  customer,
  onSave,
}: {
  customer?: any;
  onSave: () => void;
}) {
  const { act, busy, notice } = useAction();
  return (
    <form
      className="form-grid"
      onSubmit={async (e) => {
        e.preventDefault();
        const f = Object.fromEntries(new FormData(e.currentTarget));
        if (
          await act(
            customer ? "customers/" + customer.id : "customers",
            { ...f, value: Number(f.value) },
            customer ? "PUT" : "POST",
          )
        )
          onSave();
      }}
    >
      {Object.entries({
        name: "Company name",
        industry: "Industry",
        contact: "Contact email",
        csm: "Success manager",
        plan: "Plan",
        value: "Annual contract value (INR)",
        renewal: "Renewal date",
      }).map(([k, v]) => (
        <label key={k}>
          {v}
          <input
            required
            name={k}
            defaultValue={customer?.[k]}
            type={
              k === "value"
                ? "number"
                : k === "contact"
                  ? "email"
                  : k === "renewal"
                    ? "date"
                    : "text"
            }
          />
        </label>
      ))}
      <Button disabled={busy}>Save customer</Button>
      <Notice text={notice} />
    </form>
  );
}
export function CustomerPage({ risk = false }: { risk?: boolean }) {
  const q = useData("customers?limit=500"),
    me = useData("me"),
    { act, notice } = useAction();
  const [term, setTerm] = useState(""),
    [filter, setFilter] = useState("All health levels"),
    [sort, setSort] = useState("Risk score"),
    [create, setCreate] = useState(false);
  const rows = (q.data || [])
    .filter(
      (c: any) =>
        c.name.toLowerCase().includes(term.toLowerCase()) &&
        (filter === "All health levels" || c.risk.category === filter),
    )
    .sort((a: any, b: any) =>
      sort === "Name"
        ? a.name.localeCompare(b.name)
        : sort === "Contract value"
          ? b.value - a.value
          : b.risk.score - a.risk.score,
    );
  return (
    <>
      <Title
        kicker="ACCOUNT INTELLIGENCE"
        title={risk ? "Risk Center" : "Customers"}
        description={
          risk
            ? "Rank accounts by deterministic risk and inspect the evidence behind each score."
            : "Manage customer relationships, subscription details, and renewal dates."
        }
      >
        {!risk && me.data?.role === "manager" && (
          <Button onClick={() => setCreate(!create)}>
            <Plus size={16} />
            {create ? "Close form" : "Add customer"}
          </Button>
        )}
      </Title>
      {create && (
        <Panel title="New customer">
          <CustomerForm onSave={() => setCreate(false)} />
        </Panel>
      )}
      <Panel title={risk ? "Risk rankings" : "Customer directory"}>
        <div className="toolbar">
          <label className="search">
            <Search size={16} />
            <input
              aria-label="Search customers"
              placeholder="Search accounts…"
              value={term}
              onChange={(e) => setTerm(e.target.value)}
            />
          </label>
          <select
            aria-label="Filter health"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
          >
            {[
              "All health levels",
              "Healthy",
              "Needs Attention",
              "High Risk",
            ].map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
          <select
            aria-label="Sort customers"
            value={sort}
            onChange={(e) => setSort(e.target.value)}
          >
            {["Risk score", "Name", "Contract value"].map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </div>
        {q.data ? <Accounts rows={rows} /> : <State query={q} />}
      </Panel>
      {!risk && me.data?.role === "manager" && (
        <Panel title="Import customers">
          <label>
            Choose a CSV with the customer fields
            <input
              type="file"
              accept=".csv"
              onChange={(e) => {
                if (e.target.files?.[0])
                  void act(
                    "import",
                    fileData(e.target.files[0]),
                    "POST",
                    "Customers imported",
                  );
              }}
            />
          </label>
          <Notice text={notice} />
        </Panel>
      )}
    </>
  );
}
export function Detail() {
  const { id } = useParams(),
    { act, busy, notice } = useAction(),
    q = useData("customers/" + id),
    me = useData("me"),
    [editing, setEdit] = useState(false);
  if (!q.data) return <State query={q} />;
  const c = q.data;
  return (
    <>
      <Title
        kicker="CUSTOMER PROFILE"
        title={c.name}
        description={[
          c.industry,
          c.plan,
          c.synthetic ? "Synthetic demo account" : "Customer account",
        ].join(" · ")}
      >
        {me.data?.role === "manager" && (
          <Link
            className="btn btn-primary"
            to={
              "/copilot?q=" + encodeURIComponent("Draft outreach for " + c.name)
            }
          >
            <Sparkles size={16} /> Draft outreach
          </Link>
        )}
      </Title>
      <div className="charts">
        <Panel title="Risk assessment">
          <div className="score">
            {c.risk.score}
            <small>/100</small> <Badge value={c.risk.category} />
          </div>
          {c.risk.factors.map((f: any) => (
            <div className="line" key={f.label}>
              <span>
                {f.label}
                <em>{f.evidence}</em>
              </span>
              <b>+{f.points}</b>
            </div>
          ))}
          {c.risk.warnings.map((s: string) => (
            <Notice key={s} text={s} />
          ))}
          {!c.risk.factors.length && <p>No active risk factors.</p>}
        </Panel>
        <Panel title="Subscription">
          <dl>
            {Object.entries({
              "Success manager": c.csm,
              Plan: c.plan,
              "Contract value": money(c.value),
              "Renewal date": c.renewal,
              Contact: c.contact || "Restricted",
            }).map(([k, v]) => (
              <div key={k}>
                <dt>{k}</dt>
                <dd>{v as string}</dd>
              </div>
            ))}
          </dl>
          {me.data?.role === "manager" && (
            <Button variant="outline" onClick={() => setEdit(!editing)}>
              Edit customer
            </Button>
          )}
        </Panel>
      </div>
      {editing && (
        <Panel title="Edit customer">
          <CustomerForm customer={c} onSave={() => setEdit(false)} />
        </Panel>
      )}
      {me.data?.role === "manager" && <AccountActivity key={c.id} id={c.id} asOf={c.as_of} />}
      <Panel title="Product usage">
        <Trend rows={c.usage} />
      </Panel>
      <div className="charts">
        <Panel title="Support tickets">
          <Notice text={notice} />
          {c.tickets.map((t: any) => (
            <div className="line" key={t.id}>
              {t.title}
              <Badge value={t.status} />
              {me.data?.role === "manager" && t.status !== "Resolved" && <Button variant="outline" disabled={busy} onClick={() => act("customers/"+c.id+"/tickets/"+t.id+"/resolve", undefined, "PUT", "Ticket resolved.")}>Resolve</Button>}
            </div>
          ))}
        </Panel>
        <Panel title="Engagement history">
          {c.interactions.map((i: any) => (
            <div className="line" key={i.id}>
              <CalendarDays size={15} />
              {i.note}
              <time>{i.day}</time>
            </div>
          ))}
        </Panel>
      </div>
    </>
  );
}
function Evidence({ w }: { w: any }) {
  const r = w.result;
  if (!r) return <Notice text={w.status} />;
  return (
    <div className="answer">
      <small>
        {w.mode === "mock" ? "DETERMINISTIC MOCK" : "CLAUDE"} · {w.status}
      </small>
      <h3>{r.summary}</h3>
      {r.risk_assessment.map((risk: any) => (
        <section key={risk.customer_id}>
          <Badge value={risk.category} />
          {risk.factors.map((f: any) => (
            <div className="line" key={f.label}>
              <span>
                {f.label}
                <em>{f.evidence}</em>
              </span>
              <b>+{f.points}</b>
            </div>
          ))}
          <Link to={"/customers/" + risk.customer_id}>
            Open customer profile
          </Link>
        </section>
      ))}
      {r.proposed_actions.map((d: any) => (
        <div key={d.customer_id}>
          <h3>{d.subject}</h3>
          <p className="email-body">{d.body}</p>
        </div>
      ))}
      {r.warnings.map((s: string) => (
        <Notice key={s} text={s} />
      ))}
      {r.supporting_evidence.map((e: any, i: number) => (
        <div key={i}>
          {Array.isArray(e.result) && e.result[0]?.risk ? (
            <Accounts rows={e.result} />
          ) : (
            <details>
              <summary>{e.name.replaceAll("_", " ")} · evidence</summary>
              <pre>{JSON.stringify(e.result, null, 2)}</pre>
            </details>
          )}
        </div>
      ))}
      {r.playbook_citations.map((c: any) => (
        <blockquote key={c.chunk}>
          {c.text}
          <cite>{c.chunk}</cite>
        </blockquote>
      ))}
      {r.proposed_actions.length > 0 && (
        <Link to={"/approvals?thread=" + encodeURIComponent(w.thread)} className="btn btn-outline">
          Review pending draft <ArrowRight size={15} />
        </Link>
      )}
      <details>
        <summary>Execution timeline</summary>
        {w.traces.map((t: any, i: number) => (
          <div key={i} className="line">
            {t.name}
            <em>
              {t.status} · {t.ms} ms{" "}
              {t.details?.transport && " · " + t.details.transport}
            </em>
          </div>
        ))}
      </details>
    </div>
  );
}
export function Copilot() {
  const profile = useData("me");
  const [params] = useSearchParams(),
    [input, setInput] = useState(params.get("q") || ""),
    [mcp, setMcp] = useState(false),
    [chat, setChat] = useState<any[]>([]);
  const { act, busy, notice } = useAction();
  async function ask(q: string) {
    if (!q.trim()) return;
    const w = await act("agent", { question: q, mcp });
    if (w) {
      setChat((s) => [...s, { q, w }]);
      setInput("");
    }
  }
  return (
    <>
      <Title
        kicker="AI WORKSPACE"
        title="AI Copilot"
        description="Explore customer evidence and prepare outreach for manager review."
      />
      <section className="panel copilot">
        {!chat.length && (
          <div className="welcome">
            <div className="assistant-icon">
              <Sparkles />
            </div>
            <h2>What needs your attention?</h2>
            <p>Start with your portfolio or ask about a specific account.</p>
            <div className="suggestions">
              {[
                "List high-risk customers",
                "Show upcoming renewals",
                "Calculate risk for Neelkamal Gridworks",
              ].map((s) => (
                <Button
                  key={s}
                  variant="outline"
                  disabled={busy}
                  onClick={() => ask(s)}
                >
                  {s}
                  <ArrowRight size={14} />
                </Button>
              ))}
            </div>
          </div>
        )}
        {chat.map(({ q, w }) => (
          <div key={w.thread}>
            <div className="question">{q}</div>
            <Evidence w={w} />
          </div>
        ))}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void ask(input);
          }}
        >
          <label>
            Ask about your accounts
            <textarea
              required
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Which customers have upcoming renewals?"
              maxLength={2000}
            />
          </label>
          <div className="toolbar">
            {!profile.data?.free_host && <label className="check">
              <input
                type="checkbox"
                checked={mcp}
                onChange={(e) => setMcp(e.target.checked)}
              />{" "}
              Use local MCP tools
            </label>}
            <Button disabled={busy}>
              <Send size={16} />
              {busy ? "Working…" : "Ask copilot"}
            </Button>
          </div>
        </form>
        <Notice text={notice} />
      </section>
    </>
  );
}
function DraftCard({ d }: { d: any }) {
  const [editingVersion, setEditingVersion] = useState<number | null>(null),
    { act, busy, notice } = useAction();
  const edit = editingVersion !== null;
  const stale = edit && (editingVersion !== d.version || !["Approved", "Pending Approval"].includes(d.state));
  const path = "approvals/" + d.id;
  async function action(s: string) {
    await act(
      path + "/" + s,
      { version: d.version },
      "POST",
      "Decision recorded",
    );
  }
  return (
    <Panel title={d.customer}>
      <div className="toolbar">
        <Badge value={d.state} />
        <small>VERSION {d.version}</small>
        <Link to={"/customers/" + d.customer_id}>Customer context</Link>
      </div>
      {edit ? (
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            if (stale || busy) return;
            if (
              await act(
                path,
                {
                  ...Object.fromEntries(new FormData(e.currentTarget)),
                  version: editingVersion,
                },
                "PUT",
                "Revision saved",
              )
            )
              setEditingVersion(null);
          }}
        >
          <label>
            Subject
            <input defaultValue={d.subject} name="subject" required />
          </label>
          <label>
            Body
            <textarea defaultValue={d.body} name="body" required />
          </label>
          {stale && <Notice text="This draft changed while you were editing. Copy your changes, cancel the edit and review the latest version." />}
            <Button disabled={busy || stale}>Save revision</Button>
        </form>
      ) : (
        <>
          <h3>{d.subject}</h3>
          <p className="email-body">{d.body}</p>
        </>
      )}
      <div className="toolbar">
        {(edit || ["Approved", "Pending Approval"].includes(d.state)) && (
          <Button variant="outline" disabled={busy} onClick={() => setEditingVersion(edit ? null : d.version)}>
            {edit ? "Cancel edit" : "Edit draft"}
          </Button>
        )}
        {!edit && d.state === "Pending Approval" && (
          <>
            <Button disabled={busy} onClick={() => action("approve")}>
              Approve
            </Button>
            <Button
              disabled={busy}
              variant="outline"
              onClick={() => action("reject")}
            >
              Reject
            </Button>
          </>
        )}
        {!edit && d.state === "Approved" && (
          <Button
            disabled={busy}
            onClick={() => {
              if (
                window.confirm(
                  "Execute this exact approved draft using the configured email mode?",
                )
              )
                void action("execute");
            }}
          >
            Execute approved draft
          </Button>
        )}
      </div>
      <details>
        <summary>Approval history</summary>
        {d.history.map((h: any) => (
          <p key={h.version}>
            Version {h.version} · {h.decision}
          </p>
        ))}
      </details>
      <Notice text={notice} />
    </Panel>
  );
}
export function Review({ outreach = false }: { outreach?: boolean }) {
  const [params, setParams] = useSearchParams();
  const thread = params.get("thread");
  const q = useData("approvals"),
    [filter, setFilter] = useState("All drafts");
  const rows = (q.data || []).filter(
    (d: any) => (!thread || d.thread === thread) && (filter === "All drafts" || d.state === filter),
  );
  return (
    <>
      <Title
        kicker="HUMAN REVIEW"
        title={outreach ? "Outreach" : "Approvals"}
        description="Review the exact email version and its approval history before execution."
      />
      <div className="toolbar">
        {thread && <Button variant="outline" onClick={() => {setParams({}); setFilter("All drafts");}}>Show all drafts</Button>}
        <select
          aria-label="Draft status"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
        >
          {[
            "All drafts",
            "Pending Approval",
            "Approved",
            "Rejected",
            "Simulated Delivery",
            "Sent",
            "Failed",
          ].map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
        <Link to="/copilot">Open copilot</Link>
      </div>
      {!q.data ? (
        <State query={q} />
      ) : rows.length ? (
        rows.map((d: any) => <DraftCard key={d.id} d={d} />)
      ) : (
        <p className="panel empty">No drafts match this queue.</p>
      )}
    </>
  );
}
export function Knowledge() {
  const q = useData("kb"),
    me = useData("me"),
    { act, notice, busy } = useAction(),
    [hits, setHits] = useState<any[] | null>(null);
  return (
    <>
      <Title
        kicker="GROUNDING & RETRIEVAL"
        title="Knowledge Base"
        description={me.data?.free_host ? "Search the five bundled playbooks by keyword." : "Index playbooks and inspect the passages retrieved for a question."}
      />
      {q.data ? (
        <Panel title="Document library">
          <Badge value={me.data?.free_host ? "Keyword search" : q.data.indexed ? "Indexed" : "Index required"} />
          {q.data.documents.map((d: any) => (
            <div className="line" key={d.title}>
              <FileText size={17} />
              <b>{d.title}</b>
              <em>{(d.size / 1024).toFixed(1)} KB</em>
            </div>
          ))}
          {!me.data?.free_host && me.data?.role === "manager" && (
            <div className="toolbar">
              <label>
                Upload TXT or PDF
                <input
                  type="file"
                  accept=".txt,.pdf"
                  onChange={(e) => {
                    if (e.target.files?.[0])
                      void act(
                        "kb/upload",
                        fileData(e.target.files[0]),
                        "POST",
                        "Document uploaded. Reindex to enable search.",
                      );
                  }}
                />
              </label>
              <Button
                disabled={busy}
                onClick={() =>
                  act("kb/index", undefined, "POST", "Index ready")
                }
              >
                Reindex documents
              </Button>
            </div>
          )}
        </Panel>
      ) : (
        <State query={q} />
      )}
      <Panel title="Test retrieval">
        <form
          className="toolbar"
          onSubmit={async (e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            const r = await act(
              "kb/search?q=" + encodeURIComponent(String(f.get("q"))),
              undefined,
              "GET",
            );
            if (r) setHits(r);
          }}
        >
          <input
            name="q"
            aria-label="Playbook query"
            placeholder="How should I escalate open tickets?"
            required
          />
          <Button disabled={busy}>
            <Search size={15} /> Search
          </Button>
        </form>
        {hits?.length === 0 && <p>No relevant passages found.</p>}
        {hits?.map((h) => (
          <blockquote key={h.chunk}>
            <BookOpen size={16} /> {h.text}
            <cite>
              {h.chunk} · {h.method === "keyword" ? h.matched_terms.join(", ") : h.similarity}
            </cite>
          </blockquote>
        ))}
      </Panel>
      <Notice text={notice} />
    </>
  );
}
export function EvaluationLab() {
  const q = useData("evaluations"),
    me = useData("me"),
    { act, busy, notice } = useAction();
  async function download(id: number, fmt: string) {
    const r = await fetch("/api/evaluations/" + id + "/" + fmt, {
      headers: { Authorization: "Bearer " + token },
    });
    if (!r.ok) return;
    const u = URL.createObjectURL(await r.blob()),
      a = document.createElement("a");
    a.href = u;
    a.download = "evaluation-" + id + "." + fmt;
    a.click();
    setTimeout(() => URL.revokeObjectURL(u), 1000);
  }
  return (
    <>
      <Title
        kicker="QUALITY ASSURANCE"
        title="Evaluation Lab"
        description="Compare prompt versions on a fixed, isolated customer snapshot."
      />
      {!me.data?.free_host && me.data?.role === "manager" && (
        <Panel title="Run evaluation">
          <form
            className="toolbar"
            onSubmit={(e) => {
              e.preventDefault();
              void act(
                "evaluations",
                Object.fromEntries(new FormData(e.currentTarget)),
                "POST",
                "Evaluation started",
              );
            }}
          >
            <label>
              Prompt version
              <select name="version">
                <option value="both">Compare v1 and v2</option>
                <option>v1</option>
                <option>v2</option>
              </select>
            </label>
            <label>
              Execution mode
              <select name="mode">
                <option value="mock">Deterministic mock</option>
                {me.data.mode === "live" && (
                  <option value="live">Live Claude (billable)</option>
                )}
              </select>
            </label>
            <Button disabled={busy}>
              {busy ? "Evaluating…" : "Run evaluation"}
            </Button>
          </form>
          <Notice text={notice} />
        </Panel>
      )}
      {!q.data ? (
        <State query={q} />
      ) : !q.data.length ? (
        <p className="panel empty">{me.data?.free_host ? "Run the evaluation suite locally or in GitHub Actions. The free web instance has limited memory." : "Run the suite to see measured results."}</p>
      ) : (
        q.data.map((r: any) => (
          <Panel
            key={r.id}
            title={
              "Run " + r.id + " · " + r.mode + " · " + (r.status || "Completed")
            }
          >
            <p>
              {r.model} · Dataset {r.dataset_version}
            </p>
            <div className="chart">
              <ResponsiveContainer>
                <BarChart data={r.versions}>
                  <XAxis dataKey="version" />
                  <YAxis domain={[0, 100]} />
                  <Tooltip />
                  <Bar dataKey="pass_rate" fill="#6654da" />
                </BarChart>
              </ResponsiveContainer>
            </div>
            {r.versions.map((v: any) => (
              <details key={v.version}>
                <summary>
                  {v.version} · {v.passed}/{v.cases.length} passed
                </summary>
                <pre>{JSON.stringify(v.metrics, null, 2)}</pre>
                {v.cases
                  .filter((c: any) => !c.passed)
                  .map((c: any) => (
                    <p key={c.id}>
                      {c.id} · {c.reason}
                    </p>
                  ))}
              </details>
            ))}
            <div className="toolbar">
              {["html", "json"].map((s) => (
                <Button
                  key={s}
                  variant="outline"
                  onClick={() => download(r.id, s)}
                >
                  Export {s.toUpperCase()}
                </Button>
              ))}
            </div>
          </Panel>
        ))
      )}
    </>
  );
}
export function ActivityLog() {
  const q = useData("activity"),
    traces = useData("traces");
  return (
    <>
      <Title
        kicker="OBSERVABILITY"
        title="Activity Logs"
        description="Review workspace changes, approval decisions, and execution outcomes."
      />
      <Panel title="Audit trail">
        {!q.data ? (
          <State query={q} />
        ) : q.data.length ? (
          q.data.map((a: any) => (
            <div className="line" key={a.id}>
              <span>
                {a.event}
                <em>{a.thread || a.request_id}</em>
              </span>
              <time>{new Date(a.created).toLocaleString()}</time>
            </div>
          ))
        ) : (
          <p>No events recorded.</p>
        )}
      </Panel>
      <Panel title="Workflow and tool events">
        {!traces.data ? (
          <State query={traces} />
        ) : traces.data.length ? (
          traces.data.map((t: any) => (
            <div className="line" key={t.id}>
              <span>
                {t.name}
                <em>{t.thread}</em>
              </span>
              <Badge value={t.status} />
              <time>{t.ms} ms</time>
            </div>
          ))
        ) : (
          <p className="empty">Run the copilot to see execution events.</p>
        )}
      </Panel>
    </>
  );
}
function InviteViewer() {
  const { act, notice, busy } = useAction();
  const [code, setCode] = useState("");
  return <Panel title="Invite a viewer">
    <p>Viewers can see this workspace’s customer portfolio. Share the account name and code privately. The code expires in 24 hours.</p>
    <form onSubmit={async e => {
      e.preventDefault();
      setCode("");
      const result = await act("invites", Object.fromEntries(new FormData(e.currentTarget)));
      if (result) setCode(result.code);
    }}>
      <label>New account name<input name="name" required maxLength={120} disabled={busy} onChange={() => setCode("")} /></label>
      <Button disabled={busy}>Generate invitation</Button>
      {notice && <p role="alert">{notice}</p>}
      {code && <label>Invitation code<input readOnly value={code} onFocus={e => e.target.select()} /></label>}
    </form>
  </Panel>;
}

export function Preferences() {
  const me = useData("me"),
    { act, notice, busy } = useAction();
  const [compact, setCompact] = useState(
    localStorage.getItem("compact") === "yes",
  );
  return (
    <>
      <Title kicker="WORKSPACE CONTROLS" title="Settings & feedback" />
        {me.data?.role === "manager" && <InviteViewer />}
      <Panel title="Environment">
        <dl>
          {Object.entries({
            "AI execution": me.data?.mode,
            "Configured model": me.data?.model,
            "Email delivery": me.data?.email_mode,
            "MCP transport": me.data?.mcp,
            "Workspace data": "Includes synthetic demonstration accounts",
          }).map(([k, v]) => (
            <div key={k}>
              <dt>{k}</dt>
              <dd>{v as string}</dd>
            </div>
          ))}
        </dl>
        <label className="check">
          <input
            type="checkbox"
            checked={compact}
            onChange={(e) => {
              setCompact(e.target.checked);
              localStorage.setItem("compact", e.target.checked ? "yes" : "no");
              document.body.classList.toggle("compact", e.target.checked);
            }}
          />{" "}
          Compact tables
        </label>
      </Panel>
      <Panel title="Share feedback">
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            const form = e.currentTarget;
            if (
              await act(
                "feedback",
                Object.fromEntries(new FormData(form)),
                "POST",
                "Feedback recorded",
              )
            )
              form.reset();
          }}
        >
          <label>
            Category
            <select name="category">
              {[
                "Incorrect answer",
                "Missing feature",
                "Interface",
                "Workflow",
                "Suggestion",
              ].map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </label>
          <label>
            What happened?
            <textarea name="message" required minLength={3} />
          </label>
          <Button disabled={busy}>Submit feedback</Button>
          <Notice text={notice} />
        </form>
      </Panel>
    </>
  );
}
