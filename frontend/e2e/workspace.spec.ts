import { test, expect } from "@playwright/test";
test("sign in, inspect risk, prepare outreach, approve and audit simulated delivery", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByLabel("Account name").fill("browser-fixture");
  await page
    .getByLabel("Password", { exact: true })
    .fill("ephemeral-browser-passphrase");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(
    page.getByRole("heading", { name: "Portfolio overview" }),
  ).toBeVisible();
  if (process.env.CAPTURE_OVERVIEW) {
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.locator(".recharts-area-area").first().waitFor();
    await page.screenshot({
      path: "../docs/overview.png",
      animations: "disabled",
    });
  }
  await page.getByRole("link", { name: "Risk Center", exact: true }).click();
  await page
    .getByRole("link", { name: "Open Neelkamal Gridworks", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Risk assessment" }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Draft outreach" }).click();
  await page.getByRole("button", { name: "Ask copilot" }).click();
  await page.getByRole("link", { name: "Review pending draft" }).click();
  await page.getByRole("button", { name: "Approve", exact: true }).click();
  page.once("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: "Execute approved draft" }).click();
  await expect(
    page.getByText("Simulated Delivery", { exact: true }).last(),
  ).toBeVisible();
  await page.getByRole("link", { name: "Activity Logs", exact: true }).click();
  await expect(page.getByText("Simulated delivery recorded")).toBeVisible();
});

test("mobile navigation, knowledge retrieval status and feedback", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page.getByLabel("Account name").fill("browser-fixture");
  await page
    .getByLabel("Password", { exact: true })
    .fill("ephemeral-browser-passphrase");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(
    page.getByRole("heading", { name: "Portfolio overview" }),
  ).toBeVisible();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
  await page.getByTitle("Knowledge Base", { exact: true }).click();
  await expect(
    page.getByText("Support escalation", { exact: true }),
  ).toBeVisible();
  await page.getByTitle("Evaluation Lab", { exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Run evaluation" }),
  ).toBeVisible();
  await page.getByTitle("Settings & feedback", { exact: true }).click();
  await page
    .getByLabel("What happened?")
    .fill("Browser fixture confirms feedback submission.");
  await page.getByRole("button", { name: "Submit feedback" }).click();
  await expect(
    page.getByText("Feedback recorded", { exact: true }),
  ).toBeVisible();
});

test("manager records a check-in and resolves a support issue", async ({ page }) => {
  await page.goto("/customers/1");
  await page.getByLabel("Account name").fill("browser-fixture");
  await page.getByLabel("Password", { exact: true }).fill("ephemeral-browser-passphrase");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.locator(".score")).toContainText("100/100");
  await page.getByLabel("Engagement notes").fill("Champion confirmed the renewal review date.");
  await page.getByRole("button", { name: "Save activity" }).click();
  await expect(page.locator(".score")).toContainText("85/100");
  await expect(page.locator(".line").filter({ hasText: "Champion confirmed the renewal review date." })).toBeVisible();
  await page.getByRole("button", { name: "Resolve", exact: true }).first().click();
  await expect(page.locator(".score")).toContainText("65/100");
});
