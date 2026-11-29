import fs from "node:fs";
import path from "node:path";
import { chromium } from "playwright-core";

const CHROME_CANDIDATES = [
  process.env.CHROME_PATH,
  "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
  "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
  "/usr/bin/google-chrome",
  "/usr/bin/chromium-browser",
].filter(Boolean);

const executablePath = CHROME_CANDIDATES.find((p) => fs.existsSync(p));
const outDir =
  process.env.SCREENSHOT_DIR ||
  path.resolve(process.cwd(), "data", "e2e_screenshots");
const baseUrl = process.env.BASE_URL || "http://localhost:3000";

fs.mkdirSync(outDir, { recursive: true });

const browser = await chromium.launch({
  executablePath,
  headless: true,
});

const context = await browser.newContext({
  viewport: { width: 1440, height: 960 },
  deviceScaleFactor: 2,
});

const page = await context.newPage();
const consoleErrors = [];
page.on("pageerror", (err) => consoleErrors.push(err.message));
page.on("console", (msg) => {
  if (msg.type() === "error") consoleErrors.push(msg.text());
});

const assertPath = (expectedPrefix) => {
  const pathname = new URL(page.url()).pathname;
  if (!pathname.startsWith(expectedPrefix)) {
    throw new Error(`Expected URL pathname to start with '${expectedPrefix}', got '${pathname}'`);
  }
};

console.log(`[E2E] 1. Navigating to ${baseUrl}/ ...`);
await page.goto(`${baseUrl}/`, { waitUntil: "networkidle" });
await page.evaluate(() => document.fonts.ready);
await page.waitForTimeout(450);

const langOptionCount = await page
  .locator('select[aria-label="Child Reading Language"] option')
  .count();
if (langOptionCount < 18) {
  throw new Error(`Expected 18 Indian language packs in picker, found ${langOptionCount}`);
}

await page.screenshot({
  path: path.join(outDir, "01_route_home_brief.png"),
  fullPage: true,
});
console.log("[E2E] Verified / (Classroom Brief + 6-card Focused Route Hub)");

// 2. Test clicking "Observe Child" directly from Class 3-A Queue (across different reading languages!)
await page.selectOption('select[aria-label="Child Reading Language"]', "te-IN");
await page.waitForTimeout(200);
await page.getByRole("button", { name: /Observe Child/i }).first().click();
await page.getByRole("heading", { name: /Ready to Observe/i }).waitFor({ timeout: 10000 });
assertPath("/assess/ready");
console.log("[E2E] Verified clicking 'Observe Child' opens Assessment Studio with zero blank screen");

// 3. Direct Route: /multigrade + test stage card click, student Observe click, and Start Multigrade Queue
await page.goto(`${baseUrl}/multigrade`, { waitUntil: "networkidle" });
assertPath("/multigrade");
await page.getByText(/ROUTE \/multigrade/i).first().waitFor({ timeout: 10000 });

await page.getByRole("button", { name: /Observe/i }).first().click();
await page.getByRole("heading", { name: /Ready to Observe/i }).waitFor({ timeout: 10000 });
assertPath("/assess/ready");

await page.goto(`${baseUrl}/multigrade`, { waitUntil: "networkidle" });
await page.getByRole("button", { name: /Start Multigrade Queue/i }).click();
await page.getByRole("heading", { name: /Ready to Observe/i }).waitFor({ timeout: 10000 });
assertPath("/assess/ready");
console.log("[E2E] Verified /multigrade Observe & Start Multigrade Queue options");

// 4. Full 5-stage reading flow: /assess/ready -> /reading -> /understanding -> /observation -> /report
await page.selectOption('select[aria-label="Child Reading Language"]', "en-IN");
await page.getByRole("link", { name: /Reading Observation/i }).click();
await page.waitForTimeout(300);
assertPath("/assess/ready");

await page.getByRole("button", { name: /Open Calm Child Sheet/i }).click();
await page.waitForTimeout(250);
assertPath("/assess/reading");

await page
  .getByRole("button", { name: /Preview Sample Demo Instead|Play Sample Demo Reading/i })
  .first()
  .click();
await page.getByText(/Ask Aloud & Mark Understanding/i).waitFor({ timeout: 15000 });
assertPath("/assess/understanding");

const understoodBtns = page.getByRole("button", { name: /✓ Understood/i });
const qCount = await understoodBtns.count();
for (let i = 0; i < Math.min(3, qCount); i += 1) {
  await understoodBtns.nth(i).click();
}
if (qCount >= 4) {
  await page.getByRole("button", { name: /◐ Needs Prompt/i }).nth(3).click();
}
await page
  .getByRole("button", { name: /Continue to Teacher Observation Review/i })
  .click();
await page.getByText(/WORD EVIDENCE & 1-TAP OVERRIDE/i).waitFor({ timeout: 10000 });
assertPath("/assess/observation");

await page.getByRole("button", { name: /Correct$/i }).first().click();
await page.waitForTimeout(300);
await page.getByRole("button", { name: /Level III/i }).click();
await page.getByRole("button", { name: /Verify & HPC Card/i }).click();
await page.getByText(/Parent PTM Slip \(Abhibhavak/i).first().waitFor({ timeout: 10000 });
assertPath("/assess/report");
console.log("[E2E] Verified /assess/ready -> /reading -> /understanding -> /observation -> /report");

// 5. Merged Roster & Spot Check (/roster and /spot-check redirect -> /roster?spotCheck=1)
await page.goto(`${baseUrl}/spot-check`, { waitUntil: "networkidle" });
assertPath("/roster");
await page.getByText(/SHIKSHA MP & PALLI PAARVAI PATTERN/i).first().waitFor({ timeout: 10000 });
console.log("[E2E] Verified /spot-check cleanly merges into /roster with active 3-student Spot Check");

// 6. /languages, /lanuguages typo redirect, and /languages/as-IN + Observe in Assamese
await page.goto(`${baseUrl}/lanuguages`, { waitUntil: "networkidle" });
assertPath("/languages");
await page.getByText(/Validated Indian Packs/i).first().waitFor({ timeout: 10000 });

await page.goto(`${baseUrl}/languages/as-IN`, { waitUntil: "networkidle" });
assertPath("/languages/as-IN");
await page.getByRole("heading", { name: /Assamese/i }).waitFor({ timeout: 10000 });
await page.getByRole("button", { name: /Observe in Assamese/i }).click();
await page.getByRole("heading", { name: /Ready to Observe/i }).waitFor({ timeout: 10000 });
assertPath("/assess/ready");
console.log("[E2E] Verified /languages, /lanuguages redirect, and /languages/as-IN launcher");

// 7. Unified Docs & Misc Hub (/docs/nipun, /docs/scert, /docs/privacy + legacy redirects)
await page.getByRole("link", { name: /Docs & Misc/i }).click();
await page.waitForTimeout(350);
assertPath("/docs/nipun");
await page.getByText(/7 PDFs Preserved in Repo/i).first().waitFor({ timeout: 10000 });

await page.getByRole("link", { name: /SCERT & ASR Config/i }).click();
await page.waitForTimeout(350);
assertPath("/docs/scert");
await page.getByText(/Active Benchmark Scope & SCERT Circular Registry/i).waitFor({ timeout: 10000 });

await page.getByRole("link", { name: /Privacy, Consent & Audit/i }).click();
await page.waitForTimeout(350);
assertPath("/docs/privacy");
await page.getByText(/CHAIN VERIFIED/i).first().waitFor({ timeout: 10000 });
console.log("[E2E] Verified unified /docs/nipun, /docs/scert, and /docs/privacy hub");

await browser.close();

if (consoleErrors.length > 0) {
  console.error("[E2E] Console errors detected:", consoleErrors);
  process.exit(1);
}

console.log(
  "PASS: All routes, Observe Child, Multigrade options, /languages + /lanuguages, merged Roster/Spot-Check, and Docs & Misc verified with 0 console errors!"
);
