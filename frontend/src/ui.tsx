import type { ReactNode } from "react";
import { ChevronRight, ArrowUpRight } from "lucide-react";
import { Link } from "react-router-dom";
import { money } from "./api";
export function Title({
  kicker,
  title,
  description,
  children,
}: {
  kicker: string;
  title: string;
  description?: string;
  children?: ReactNode;
}) {
  return (
    <header className="title">
      <div>
        <small>{kicker}</small>
        <h1>{title}</h1>
        {description && <p>{description}</p>}
      </div>
      {children}
    </header>
  );
}
export function Badge({ value }: { value: string }) {
  return (
    <span
      className={
        "badge " +
        (value === "High Risk" || value === "Failed"
          ? "red"
          : value === "Healthy" ||
              value === "Approved" ||
              value === "Simulated Delivery"
            ? "green"
            : "amber")
      }
    >
      {value}
    </span>
  );
}
export function State({ query }: { query: any }) {
  return query.isError ? (
    <p role="alert" className="notice">
      {query.error.message}
    </p>
  ) : (
    <div aria-label="Loading" className="skeleton" />
  );
}
export function Notice({ text }: { text?: string }) {
  return text ? (
    <p role="status" className="notice">
      {text}
    </p>
  ) : null;
}
export function Panel({
  title,
  link,
  children,
}: {
  title: string;
  link?: string;
  children: ReactNode;
}) {
  return (
    <section className="panel">
      <div className="panel-head">
        <h2>{title}</h2>
        {link && (
          <Link to={link}>
            View all <ArrowUpRight size={14} />
          </Link>
        )}
      </div>
      {children}
    </section>
  );
}
export function Accounts({ rows }: { rows: any[] }) {
  return rows.length ? (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th>Account</th>
            <th>Health</th>
            <th>Score</th>
            <th>Contract</th>
            <th>Renewal</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {rows.map((c) => (
            <tr key={c.id}>
              <td>
                <Link className="account" to={"/customers/" + c.id}>
                  <span className={"avatar tone" + (c.id % 4)}>
                    {c.name
                      .split(" ")
                      .map((s: string) => s[0])
                      .slice(0, 2)
                      .join("")}
                  </span>
                  <span>
                    {c.name}
                    <em>{c.industry}</em>
                  </span>
                </Link>
              </td>
              <td>
                <Badge value={c.risk.category} />
              </td>
              <td>{c.risk.score}</td>
              <td>{money(c.value)}</td>
              <td>{c.renewal || "—"}</td>
              <td>
                <Link aria-label={"Open " + c.name} to={"/customers/" + c.id}>
                  <ChevronRight size={16} />
                </Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  ) : (
    <p className="empty">No matching accounts.</p>
  );
}
