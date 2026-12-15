import { afterEach, expect, it, vi } from "vitest";
import { auth, money, request } from "./api";
afterEach(() => {
  vi.unstubAllGlobals();
  auth("");
});
it("sends the in-memory session and exact reviewed version", async () => {
  const fetch = vi
    .fn()
    .mockResolvedValue({ ok: true, json: async () => ({ state: "Approved" }) });
  vi.stubGlobal("fetch", fetch);
  auth("fixture");
  await request("approvals/1/approve", "POST", { version: 3 });
  expect(fetch).toHaveBeenCalledWith(
    "/api/approvals/1/approve",
    expect.objectContaining({
      body: '{"version":3}',
      headers: {
        "X-Workspace": "1",
        Authorization: "Bearer fixture",
        "Content-Type": "application/json",
      },
    }),
  );
});
it("surfaces rejected decisions", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      ok: false,
      status: 400,
      json: async () => ({ detail: "Draft changed" }),
    }),
  );
  await expect(
    request("approvals/1/execute", "POST", { version: 1 }),
  ).rejects.toThrow("Draft changed");
});
it("formats contract exposure using Indian rupee grouping", () =>
  expect(money(1260000)).toBe("₹12,60,000"));
