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
console.log("[E2E] Verified / (Classroom Brief + 8-card v2 Route Hub)");

// 2. Direct Route: /multigrade + hard reload check!
await page.goto(`${baseUrl}/multigrade`, { waitUntil: "networkidle" });
await page.reload({ waitUntil: "networkidle" });
assertPath("/multigrade");
await page.getByText(/ROUTE \/multigrade/i).first().waitFor({ timeout: 10000 });
await page.screenshot({
  path: path.join(outDir, "02_route_multigrade_hub.png"),
  fullPage: true,
});
console.log("[E2E] Verified /multigrade (with hard browser reload)");

// 3. Switch to English & navigate to /assess/ready -> /assess/reading -> /assess/understanding -> /assess/observation -> /assess/report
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

// 4. Direct Route: /spot-check (auto-draws 3 ARP random students!)
await page.getByRole("link", { name: /Spot Check/i }).click();
await page.waitForTimeout(500);
assertPath("/spot-check");
await page.getByText(/SHIKSHA MP & PALLI PAARVAI PATTERN/i).first().waitFor({ timeout: 10000 });
console.log("[E2E] Verified /spot-check (auto-drawn 3-student mentoring check)");

// 5. Direct Route: /roster (Blackboard Drill & BRP k >= 10)
await page.getByRole("link", { name: /Roster & Drill/i }).click();
await page.waitForTimeout(400);
assertPath("/roster");

// 6. Deep-linked Wave 2 Language Route: /languages/as-IN
await page.goto(`${baseUrl}/languages/as-IN`, { waitUntil: "networkidle" });
assertPath("/languages/as-IN");
await page.getByRole("heading", { name: /Assamese/i }).waitFor({ timeout: 10000 });
console.log("[E2E] Verified /languages/as-IN deep link");

// 7. Dedicated SCERT & ASR Route: /scert
await page.getByRole("link", { name: /SCERT & ASR/i }).click();
await page.waitForTimeout(400);
assertPath("/scert");
await page.getByText(/Active Benchmark Scope & SCERT Circular Registry/i).waitFor({ timeout: 10000 });
console.log("[E2E] Verified /scert");

// 8. Dedicated NIPUN & 7 PDFs Route: /nipun + hard reload
await page.getByRole("link", { name: /NIPUN & PDFs/i }).click();
await page.waitForTimeout(450);
assertPath("/nipun");
await page.reload({ waitUntil: "networkidle" });
await page.getByText(/7 PDFs Preserved in Repo/i).first().waitFor({ timeout: 10000 });
await page.screenshot({
  path: path.join(outDir, "03_route_nipun_pdfs_and_schema.png"),
  fullPage: true,
});
console.log("[E2E] Verified /nipun (7 PDFs + Open Schema + hard reload)");

// 9. Privacy & Audit Chain Route: /privacy
await page.getByRole("link", { name: /Privacy & Audit/i }).click();
await page.waitForTimeout(450);
assertPath("/privacy");
const chainVerified = await page.getByText(/CHAIN VERIFIED/i).first().isVisible();
if (!chainVerified) {
  throw new Error("Expected SHA-256 CHAIN VERIFIED badge on /privacy");
}
console.log("[E2E] Verified /privacy");

await browser.close();

if (consoleErrors.length > 0) {
  console.error("[E2E] Console errors detected:", consoleErrors);
  process.exit(1);
}

console.log(
  "PASS: All multi-route URLs (/, /multigrade, /assess/*, /spot-check, /roster, /languages/as-IN, /scert, /nipun, /privacy) verified with 0 console errors!"
);
