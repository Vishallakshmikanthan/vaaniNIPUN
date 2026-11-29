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
  "C:\\Users\\Lenovo\\.gemini\\antigravity\\brain\\94815d80-3fce-4414-b7a5-2e341fcddf43";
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

console.log(`[E2E] Navigating to ${baseUrl}...`);
await page.goto(baseUrl, { waitUntil: "networkidle" });
await page.evaluate(() => document.fonts.ready);
await page.waitForTimeout(400);

await page.screenshot({
  path: path.join(outDir, "01_classroom_brief_home.png"),
  fullPage: true,
});
console.log("[E2E] Captured 01_classroom_brief_home.png");

// Test UI language switch to Hindi and back to English
await page.selectOption('select[aria-label="Teacher UI Language"]', "hi-IN");
await page.waitForTimeout(250);
const hindiNavVisible = await page.getByText("नया पठन आकलन").isVisible();
if (!hindiNavVisible) {
  throw new Error("Expected Hindi localized nav tab 'नया पठन आकलन' to be visible");
}
await page.selectOption('select[aria-label="Teacher UI Language"]', "en-IN");
await page.waitForTimeout(200);

// Select English (India) reading language & open Assessment Setup
await page.selectOption('select[aria-label="Child Reading Language"]', "en-IN");
await page.getByRole("button", { name: "New Assessment" }).click();
await page.waitForTimeout(300);
await page.screenshot({
  path: path.join(outDir, "02_student_setup_and_passages.png"),
  fullPage: true,
});
console.log("[E2E] Captured 02_student_setup_and_passages.png");

// Open Calm Alabaster Child Reading Sheet
await page.getByRole("button", { name: /Open Calm Child Reading Sheet/i }).click();
await page.waitForTimeout(250);
await page.screenshot({
  path: path.join(outDir, "03_calm_child_reading_sheet.png"),
  fullPage: true,
});
console.log("[E2E] Captured 03_calm_child_reading_sheet.png");

// Run 1-Click Sample Demo (fast animation into Teacher Review)
await page.getByRole("button", { name: /Run 1-Click Sample Reading/i }).first().click();
await page.getByText(/EXPLAINABLE WORD EVIDENCE/i).waitFor({ timeout: 15000 });
await page.waitForTimeout(300);
await page.screenshot({
  path: path.join(outDir, "04_teacher_review_word_chips.png"),
  fullPage: true,
});
console.log("[E2E] Captured 04_teacher_review_word_chips.png");

// Trigger Hinglish Voice Override via Floating Voice Dock
await page.getByRole("button", { name: /Forest sahi bola tha approve karo/i }).click();
await page.waitForTimeout(450);
const undoOneVisible = await page.getByRole("button", { name: /Undo.*\(1\)/i }).isVisible();
if (!undoOneVisible) {
  throw new Error("Expected Undo Override (1) after Hinglish voice override on 'forest'");
}

// Capture updated Review screen after Voice Override, then Teacher Verify & Lock Score
await page.getByRole("button", { name: /Teacher Verify/i }).click();
await page.waitForTimeout(300);
await page.screenshot({
  path: path.join(outDir, "05_indic_report_card.png"),
  fullPage: true,
});
console.log("[E2E] Captured 05_indic_report_card.png");

// Roster & Instructional Akshara Bottleneck Heatmap
await page.getByRole("button", { name: "Roster & Insights" }).click();
await page.waitForTimeout(450);
await page.screenshot({
  path: path.join(outDir, "06_roster_and_akshara_heatmap.png"),
  fullPage: true,
});
console.log("[E2E] Captured 06_roster_and_akshara_heatmap.png");

// Switch to BRP Role (k >= 10 k-anonymity guard)
await page.selectOption('select[aria-label="Active Persona Role"]', "crp_brp");
await page.waitForTimeout(450);
await page.screenshot({
  path: path.join(outDir, "07_brp_k_anonymity_guard.png"),
  fullPage: true,
});
console.log("[E2E] Captured 07_brp_k_anonymity_guard.png");
await page.selectOption('select[aria-label="Active Persona Role"]', "teacher");
await page.waitForTimeout(250);

// Language Packs & ASR Provider Matrix (select Hindi to show Devanagari equivalences)
await page.getByRole("button", { name: "Language Packs" }).click();
await page.waitForTimeout(400);
await page.screenshot({
  path: path.join(outDir, "08_language_packs_and_providers.png"),
  fullPage: true,
});
console.log("[E2E] Captured 08_language_packs_and_providers.png");

// DPDP Privacy & SHA-256 Hash-Chained Audit Ledger
await page.getByRole("button", { name: "Privacy & Audit" }).click();
await page.waitForTimeout(450);
const chainVerified = await page.getByText(/CHAIN VERIFIED/i).isVisible();
if (!chainVerified) {
  throw new Error("Expected SHA-256 CHAIN VERIFIED badge on Privacy & Audit screen");
}
await page.screenshot({
  path: path.join(outDir, "09_dpdp_privacy_and_audit_chain.png"),
  fullPage: true,
});
console.log("[E2E] Captured 09_dpdp_privacy_and_audit_chain.png");

// Android Classroom Phone Mobile Viewport Check (390px)
await page.setViewportSize({ width: 390, height: 844 });
await page.getByRole("button", { name: "Classroom Brief" }).click();
await page.selectOption('select[aria-label="Child Reading Language"]', "hi-IN");
await page.waitForTimeout(350);
await page.screenshot({
  path: path.join(outDir, "10_mobile_390px_classroom_brief.png"),
  fullPage: false,
});
console.log("[E2E] Captured 10_mobile_390px_classroom_brief.png");

await browser.close();

if (consoleErrors.length > 0) {
  console.error("[E2E] Console errors detected:", consoleErrors);
  process.exit(1);
}

console.log("PASS: All 10 Playwright E2E classroom journeys & visual captures succeeded with 0 console errors!");
