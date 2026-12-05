// End-to-end smoke test against a running stack (backend :8000, frontend :5173).
// Setup once: npm i -D playwright && npx playwright install chromium
// Run:        npm run e2e     (BASE_URL overrides http://localhost:5173)
import { chromium } from "playwright";
import { fileURLToPath } from "node:url";
import path from "node:path";

const BASE = process.env.BASE_URL ?? "http://localhost:5173";
const fixtures = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../data/test_datasets");
const email = `e2e-${Date.now()}@example.edu`;

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1366, height: 900 }, acceptDownloads: true });
const step = (msg) => console.log(`✓ ${msg}`);

try {
  await page.goto(BASE);
  await page.getByRole("tab", { name: "Create account" }).click();
  await page.getByLabel("Full name").fill("E2E Student");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("Password123");
  await page.getByRole("button", { name: "Create student account" }).click();
  await page.waitForURL("**/dashboard");
  step("registered and reached dashboard");

  await page.goto(`${BASE}/analysis/new`);
  await page.getByTestId("file-input").setInputFiles([
    path.join(fixtures, "documents/en_original.txt"),
    path.join(fixtures, "documents/en_copied.txt"),
  ]);
  await page.getByLabel("Title").fill("E2E document check");
  await page.getByRole("button", { name: "Start analysis" }).click();
  await page.waitForURL("**/monitor");
  step("uploaded files and started analysis");

  await page.getByRole("button", { name: "View results" }).waitFor({ timeout: 120_000 });
  for (const agent of ["supervisor", "document", "integrity"]) {
    const text = await page.getByTestId(`agent-${agent}`).innerText();
    if (!text.includes("Completed")) throw new Error(`${agent} agent did not complete: ${text}`);
  }
  step("live monitor showed all agents completed");

  await page.getByRole("button", { name: "View results" }).click();
  await page.getByTestId("match-highlight").first().waitFor();
  step("results page shows highlighted matches");

  const [download] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Download PDF" }).click()]);
  const file = await download.path();
  if (!file) throw new Error("PDF download failed");
  step("PDF report downloaded");

  await page.goto(`${BASE}/history`);
  await page.getByText("E2E document check").waitFor();
  step("submission listed in history");
  console.log("E2E smoke test passed");
} catch (error) {
  await page.screenshot({ path: "e2e-failure.png", fullPage: true });
  console.error(error);
  process.exitCode = 1;
} finally {
  await browser.close();
}
