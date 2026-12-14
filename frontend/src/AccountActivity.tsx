import { useState, type FormEvent } from "react";
import { Button } from "./components/ui/button";
import { useAction } from "./api";
import { Notice, Panel } from "./ui";

export function AccountActivity({ id, asOf }: { id: number; asOf: string }) {
  const [kind, setKind] = useState("engagement");
  const { act, busy, notice } = useAction();
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = Object.fromEntries(new FormData(form));
    const entry = kind === "usage"
      ? { kind, day: values.day, events: Number(values.events), active_users: Number(values.active_users) }
      : { ...values, kind };
    const result = await act("customers/" + id + "/activity", entry, "POST", "Account activity saved.");
    if (result) form.reset();
  }
  return <Panel title="Record account activity">
    <label>Activity type<select value={kind} onChange={e => setKind(e.target.value)}>
      <option value="engagement">Customer engagement</option>
      <option value="usage">Usage reading</option>
      <option value="ticket">Support ticket</option>
    </select></label>
    <form key={kind} onSubmit={save}>
      {kind !== "ticket" && <label>Observation date<input type="date" name="day" defaultValue={asOf} max={asOf} required /></label>}
      {kind === "engagement" && <label>Engagement notes<textarea name="note" maxLength={2000} required /></label>}
      {kind === "ticket" && <label>Issue title<input name="title" maxLength={200} required /></label>}
      {kind === "usage" && <><p className="subtitle">Use the same reporting interval as the previous reading. Saving the same date updates that reading.</p>
        <div className="form-grid"><label>Product events<input type="number" min="0" max="2147483647" name="events" required /></label>
        <label>Active users<input type="number" min="0" max="2147483647" name="active_users" required /></label></div></>}
      <Button disabled={busy}>Save activity</Button>
    </form><Notice text={notice} />
  </Panel>;
}
