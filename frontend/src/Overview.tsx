import { Link } from "react-router-dom";
import {
  Users,
  HeartPulse,
  ShieldAlert,
  CalendarDays,
  ArrowUpRight,
  Sparkles,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useData, money } from "./api";
import { Accounts, Panel, State, Title } from "./ui";
export function Trend({ rows }: { rows: any[] }) {
  return (
    <div className="chart">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart
          data={rows}
          margin={{ left: 0, right: 12, top: 10, bottom: 0 }}
        >
          <CartesianGrid
            vertical={false}
            stroke="#e9ebf3"
            strokeDasharray="4 4"
          />
          <XAxis
            dataKey="day"
            tickFormatter={(d) => d.slice(5)}
            tick={{ fontSize: 11 }}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            width={42}
            tickFormatter={(v) => (v >= 1000 ? v / 1000 + "k" : v)}
            tick={{ fontSize: 11 }}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip />
          <Area
            isAnimationActive={false}
            type="monotone"
            dataKey="events"
            stroke="#6758de"
            fill="#e9e6ff"
            strokeWidth={3}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
export default function Overview() {
  const q = useData("dashboard"),
    events = useData("activity");
  if (!q.data) return <State query={q} />;
  const d = q.data,
    dist = d.distribution;
  const cats = ["Healthy", "Needs Attention", "High Risk"];
  const colors = ["#41a68a", "#ecc164", "#e8887d"];
  const pct = cats.map((c) => (100 * (dist[c] || 0)) / (d.total || 1));
  return (
    <>
      <Title
        kicker={
          d.synthetic === d.total && d.total > 0
            ? "SYNTHETIC DEMO WORKSPACE"
            : "PORTFOLIO INTELLIGENCE"
        }
        title="Portfolio overview"
        description="Customer health, renewal exposure, and accounts that need your attention."
      >
        <Link className="btn btn-primary" to="/copilot">
          <Sparkles size={16} /> Open copilot
        </Link>
      </Title>
      <div className="metrics">
        {[
          [Users, "Total accounts", d.total],
          [HeartPulse, "Healthy accounts", dist.Healthy || 0],
          [ShieldAlert, "High-risk accounts", dist["High Risk"] || 0],
          [CalendarDays, "Renewals in 30 days", d.upcoming],
        ].map(([Icon, label, value], i) => {
          const I = Icon as typeof Users;
          return (
            <div className="metric" key={i}>
              <span className={"icon color" + i}>
                <I size={19} />
              </span>
              <span>{label as string}</span>
              <strong>{value as number}</strong>
            </div>
          );
        })}
      </div>
      <div className="charts">
        <Panel title="Product usage">
          <p className="subtitle">Portfolio-wide events by observation date</p>
          <Trend rows={d.usage} />
        </Panel>
        <Panel title="Account health">
          <div
            className="donut"
            style={{
              background:
                "conic-gradient(" +
                colors[0] +
                " 0 " +
                pct[0] +
                "%, " +
                colors[1] +
                " " +
                pct[0] +
                "% " +
                (pct[0] + pct[1]) +
                "%, " +
                colors[2] +
                " 0)",
            }}
          >
            <div>
              <strong>{d.total}</strong>
              <small>accounts</small>
            </div>
          </div>
          {cats.map((c, i) => (
            <div className="legend" key={c}>
              <i style={{ background: colors[i] }} />
              {c}
              <b>{dist[c] || 0}</b>
            </div>
          ))}
        </Panel>
      </div>
      <Panel title="Priority accounts" link="/risk">
        <p className="subtitle">
          {money(d.exposed)} in contract value across high-risk accounts
        </p>
        <Accounts rows={d.ranked.slice(0, 5)} />
      </Panel>
      <Panel title="Recent activity" link="/activity">
        {events.data?.length ? (
          events.data.slice(0, 4).map((a: any) => (
            <div className="line" key={a.id}>
              <ArrowUpRight size={16} />
              {a.event}
              <time>{new Date(a.created).toLocaleDateString()}</time>
            </div>
          ))
        ) : (
          <p className="empty">Workspace actions will appear here.</p>
        )}
      </Panel>
    </>
  );
}
