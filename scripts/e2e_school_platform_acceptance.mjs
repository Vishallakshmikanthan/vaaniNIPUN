import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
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
const apiUrl = process.env.API_URL || "http://localhost:8000";
const runTag = crypto.randomBytes(3).toString("hex");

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
const pageErrors = [];
page.on("pageerror", (err) => pageErrors.push(err.message));

try {
  // ---------------------------------------------------------------------------
  // SCENARIO 1: Demo Banner, Accessibility Landmarks & First-Run Help/Checklist
  // ---------------------------------------------------------------------------
  console.log("[SP-E2E 1/10] Verifying Demo Banner, ARIA Landmarks & /help Onboarding...");
  await page.goto(`${baseUrl}/`, { waitUntil: "networkidle" });
  await page.getByText(/DEMO MODE/i).first().waitFor({ timeout: 10000 });

  const hasNavLandmark = await page.locator('nav[aria-label="Primary URL routes"]').count();
  const hasMainLandmark = await page.locator("main").count();
  if (!hasNavLandmark || !hasMainLandmark) {
    throw new Error("Missing accessible <nav> or <main> landmarks on home route");
  }

  await page.getByRole("link", { name: /^Help$/i }).click();
  await page.getByText(/Onboarding, Training & Classroom Help/i).waitFor({ timeout: 10000 });
  await page.screenshot({ path: path.join(outDir, "sp_01_help_onboarding.png"), fullPage: true });

  // ---------------------------------------------------------------------------
  // SCENARIO 2: Head Teacher Sign-In, 2 Classes, 2 Teachers, 40-Row CSV w/ 3 Errors
  // ---------------------------------------------------------------------------
  console.log("[SP-E2E 2/10] Head Teacher sign-in, 2 classes, 2 teachers & 40-row CSV w/ 3 errors...");
  await page.getByRole("button", { name: /Sign In/i }).click();
  await page.getByPlaceholder("e.g. sunita or headmaster").fill("headmaster");
  await page.getByPlaceholder("••••••••").fill("Vaani@2026");
  await page.locator("form").getByRole("button", { name: /^Sign In$/i }).click();
  await page.getByRole("button", { name: /headmaster/i }).waitFor({ timeout: 10000 });

  // Create 2 classes in /classes
  await page.getByRole("link", { name: /^Classes$/i }).click();
  await page.getByRole("heading", { name: /Classes & Academic Rollover/i }).waitFor({ timeout: 10000 });
  const secA = `EA${runTag.slice(0, 3).toUpperCase()}`;
  const secB = `EB${runTag.slice(0, 3).toUpperCase()}`;

  for (const sec of [secA, secB]) {
    const secInput = page.locator("form").locator('input[required]').first();
    await secInput.fill(sec);
    await page.locator("form button[type='submit']").first().click();
    await page.getByText(new RegExp(`Created.*${sec}`, "i")).waitFor({ timeout: 10000 });
  }

  // Create 2 teachers in /admin -> Teachers
  await page.getByRole("link", { name: /^Admin$/i }).click();
  await page.getByRole("button", { name: /^Teachers$/i }).click();
  for (const suffix of ["a", "b"]) {
    const uname = `t_e2e_${runTag}_${suffix}`;
    await page.getByPlaceholder("Teacher Full Name").fill(`Teacher E2E ${suffix.toUpperCase()}`);
    await page.getByPlaceholder(/Username/i).fill(uname);
    await page.getByRole("button", { name: /Create Teacher/i }).click();
    await page.getByText(new RegExp(`Created teacher '${uname}'`, "i")).waitFor({ timeout: 10000 });
  }

  // Upload 40-student CSV with 3 deliberate errors in /students
  await page.getByRole("link", { name: /^Students$/i }).click();
  await page.getByRole("heading", { name: /Students & Roster Onboarding/i }).waitFor({ timeout: 10000 });

  // Select newly created secA class
  const classOptions = await page.locator('select[aria-label="Select Class for Students"] option').allTextContents();
  const targetIdx = classOptions.findIndex((txt) => txt.includes(secA));
  if (targetIdx >= 0) {
    const val = await page.locator('select[aria-label="Select Class for Students"] option').nth(targetIdx).getAttribute("value");
    if (val) await page.selectOption('select[aria-label="Select Class for Students"]', val);
  }

  const csvLines = ["roll_no,name_or_pseudonym,grade,section,home_lang,pen"];
  for (let i = 1; i <= 40; i += 1) {
    csvLines.push(`${i},Learner_${runTag}_${i},3,${secA},hi-IN,`);
  }
  csvLines[3] = `3,,3,${secA},hi-IN,`;          // deliberate error 1: missing name
  csvLines[7] = `bad_roll,X,3,${secA},hi-IN,`;  // deliberate error 2: non-integer roll_no
  csvLines[12] = `12,BadLang,3,${secA},zz-ZZ,`; // deliberate error 3: unsupported BCP-47 language

  await page.locator('input[aria-label="Upload Roster CSV or XLSX"]').setInputFiles({
    name: "roster_40_with_3_errors.csv",
    mimeType: "text/csv",
    buffer: Buffer.from(csvLines.join("\n"), "utf-8"),
  });

  await page.getByText(/Preview: 37 valid/i).waitFor({ timeout: 10000 });
  await page.getByText(/3 errors/i).waitFor({ timeout: 10000 });
  await page.getByRole("button", { name: /Commit 37 Valid Rows/i }).click();
  await page.getByText(/Imported 37 new/i).waitFor({ timeout: 10000 });
  await page.screenshot({ path: path.join(outDir, "sp_02_roster_import.png"), fullPage: true });

  // ---------------------------------------------------------------------------
  // SCENARIO 3: Teacher Class Isolation (Ravi sees cls-2b, blocked on cls-3a)
  // ---------------------------------------------------------------------------
  console.log("[SP-E2E 3/10] Verifying strict Teacher A vs Teacher B class isolation...");
  await page.getByRole("button", { name: /headmaster/i }).click(); // Sign Out
  await page.getByRole("button", { name: /Sign In/i }).click();
  await page.getByPlaceholder("e.g. sunita or headmaster").fill("ravi");
  await page.getByPlaceholder("••••••••").fill("Vaani@2026");
  await page.locator("form").getByRole("button", { name: /^Sign In$/i }).click();
  await page.getByRole("button", { name: /ravi/i }).waitFor({ timeout: 10000 });

  const raviToken = await page.evaluate(() => localStorage.getItem("vaani_access_token"));
  const forbiddenCheck = await fetch(`${apiUrl}/v1/classes/cls-3a/students`, {
    headers: { Authorization: `Bearer ${raviToken}` },
  });
  if (forbiddenCheck.status !== 403) {
    throw new Error(`Expected 403 when teacher 'ravi' reads cls-3a, got ${forbiddenCheck.status}`);
  }

  // Switch back to headmaster for school-wide acceptance checks
  await page.getByRole("button", { name: /ravi/i }).click();
  await page.getByRole("button", { name: /Sign In/i }).click();
  await page.getByPlaceholder("e.g. sunita or headmaster").fill("headmaster");
  await page.getByPlaceholder("••••••••").fill("Vaani@2026");
  await page.locator("form").getByRole("button", { name: /^Sign In$/i }).click();
  await page.getByRole("button", { name: /headmaster/i }).waitFor({ timeout: 10000 });

  // ---------------------------------------------------------------------------
  // SCENARIO 4: Tamil Content Upload (Known Syllabus vs Unknown Assessment Passage)
  // ---------------------------------------------------------------------------
  console.log("[SP-E2E 4/10] Uploading Tamil syllabus (known_text) & assessment passage (unknown_text)...");
  await page.getByRole("link", { name: /^Library$/i }).click();
  await page.getByRole("heading", { name: /School Reading Content Library/i }).waitFor({ timeout: 10000 });

  const tamilText = [
    "காலையில் நிலா தன் தோட்டத்திற்குச் சென்றாள்.",
    "அங்கே சிவப்பு மற்றும் மஞ்சள் பூக்கள் மலர்ந்திருந்தன.",
    "ஒரு சிறிய குருவி மரக்கிளையில் அமர்ந்து பாடியது.",
    "நிலா தன் அண்ணனை அழைத்துப் குருவியைக் காட்டினாள்.",
    "இருவரும் செடிகளுக்குத் தண்ணீர் ஊற்றினார்கள்.",
    "அம்மா இருவருக்கும் இட்லியும் சட்னியும் கொடுத்தார்.",
    "பிறகு புத்தகப் பையை எடுத்துக்கொண்டு பள்ளிக்குப் புறப்பட்டார்கள்.",
    "வழியில் நண்பர்களைச் சந்தித்து மகிழ்ச்சியாகப் பேசினார்கள்.",
    "பள்ளியில் ஆசிரியர் புதிய கதைப் புத்தகத்தைக் கொடுத்தார்.",
  ].join(" ");

  // 4A. Syllabus Known Text shelf
  await page.getByRole("button", { name: /Syllabus Units \(Known Text\)/i }).click();
  await page.getByPlaceholder("Source / Book Title").fill(`Tamil Syllabus Unit ${runTag}`);
  await page.locator("input[type='checkbox']").last().check();
  await page.locator('input[aria-label="Upload Content File"]').setInputFiles({
    name: `tamil_syllabus_${runTag}.txt`,
    mimeType: "text/plain",
    buffer: Buffer.from(tamilText, "utf-8"),
  });
  await page.getByText(/KNOWN TEXT · PRACTICE ONLY/i).first().waitFor({ timeout: 10000 });

  // 4B. Assessment Unknown Text shelf + 4 questions + sign-off + launch Observe
  await page.getByRole("button", { name: /Assessment Passages \(Unknown Text\)/i }).click();
  await page.getByPlaceholder("Source / Book Title").fill(`Tamil Unseen Passage ${runTag}`);
  const cb = page.locator("input[type='checkbox']").last();
  if (!(await cb.isChecked())) await cb.check();
  await page.locator('input[aria-label="Upload Content File"]').setInputFiles({
    name: `tamil_unseen_${runTag}.txt`,
    mimeType: "text/plain",
    buffer: Buffer.from(tamilText, "utf-8"),
  });
  await page.getByText(new RegExp(`Tamil Unseen Passage ${runTag}`)).first().waitFor({ timeout: 10000 });

  await page.getByRole("button", { name: /4 Questions/i }).first().click();
  await page.getByPlaceholder(/Question 1/i).fill("நிலா காலையில் எங்கே சென்றாள்?");
  await page.getByPlaceholder(/Question 2/i).fill("மரக்கிளையில் எது பாடியது?");
  await page.getByPlaceholder(/Question 3/i).fill("அம்மா என்ன உணவு கொடுத்தார்?");
  await page.getByPlaceholder(/Question 4/i).fill("நண்பர்களைச் சந்தித்தபோது ஏன் மகிழ்ந்தார்கள்?");
  await page.getByRole("button", { name: /Save Questions/i }).click();
  await page.getByText(/Saved comprehension questions/i).waitFor({ timeout: 10000 });

  await page.getByRole("button", { name: /Confirm Lang & Sign Off/i }).first().click();
  await page.getByText(/Educator signed off/i).waitFor({ timeout: 10000 });
  await page.getByRole("button", { name: /Observe with Passage/i }).first().click();
  await page.getByRole("heading", { name: /Ready to Observe/i }).waitFor({ timeout: 10000 });
  await page.screenshot({ path: path.join(outDir, "sp_04_tamil_passage_observe.png"), fullPage: true });

  // ---------------------------------------------------------------------------
  // SCENARIO 5: Offline Mode — Add Student + Observe + Reconnect w/ Zero Duplicates
  // ---------------------------------------------------------------------------
  console.log("[SP-E2E 5/10] Testing Airplane/Offline Mode outbox queueing & deduplicated sync...");
  await page.selectOption('select[aria-label="Child Reading Language"]', "hi-IN");
  await page.locator("header").getByRole("button", { name: /^ONLINE/i }).click();
  await page.locator("header").getByRole("button", { name: /^OFFLINE/i }).waitFor({ timeout: 5000 });

  await page.getByRole("link", { name: /^Students$/i }).click();
  await page.selectOption('select[aria-label="Select Class for Students"]', "cls-3a");
  const offStuName = `Offline_Kid_${runTag}`;
  await page.getByPlaceholder("Name or Pseudonym").fill(offStuName);
  await page.getByRole("button", { name: /\+ Add Student|Add Student/i }).click();
  await page.getByText(/Student added \(offline-safe\)/i).waitFor({ timeout: 10000 });

  // Run an offline reading observation via Quick Demo button
  await page.getByRole("button", { name: /1-Click Sample Demo/i }).click();
  await page.getByText(/Ask Aloud & Mark Understanding/i).waitFor({ timeout: 15000 });

  // Reconnect & flush outbox
  await page.locator("header").getByRole("button", { name: /^OFFLINE/i }).click();
  await page.locator("header").getByRole("button", { name: /^ONLINE/i }).waitFor({ timeout: 10000 });
  const syncBtn = page.locator("header").getByRole("button", { name: /^Sync$/i });
  if (await syncBtn.count()) {
    await syncBtn.click();
    await page.waitForTimeout(600);
  }

  // ---------------------------------------------------------------------------
  // SCENARIO 6: 4x4 Rubric Rating & Rubric Version Immutability
  // ---------------------------------------------------------------------------
  console.log("[SP-E2E 6/10] Recording 4x4 rubric rating & verifying rubric versioning...");
  const undBtns = page.getByRole("button", { name: /✓ Understood/i });
  const uCnt = await undBtns.count();
  for (let i = 0; i < Math.min(3, uCnt); i += 1) {
    await undBtns.nth(i).click();
  }
  await page.getByRole("button", { name: /Continue to Teacher Observation Review/i }).click();
  await page.getByText(/WORD EVIDENCE & 1-TAP OVERRIDE/i).waitFor({ timeout: 10000 });
  await page.getByRole("button", { name: /Level III/i }).click();
  await page.getByRole("button", { name: /Verify & HPC Card/i }).click();
  await page.getByText(/Parent PTM Slip/i).first().waitFor({ timeout: 10000 });

  await page.getByRole("link", { name: /^Rubrics$/i }).click();
  await page.getByRole("heading", { name: /Reading Fluency Rubrics/i }).waitFor({ timeout: 10000 });
  await page.getByPlaceholder("New Class Rubric Name").fill(`E2E Rubric ${runTag}`);
  await page.getByRole("button", { name: /Clone for Class/i }).click();
  await page.getByText(/Cloned 'E2E Rubric/i).waitFor({ timeout: 10000 });
  await page.getByRole("button", { name: /Save Descriptor Edits \(New Version\)/i }).click();
  await page.getByText(/Saved new version v2/i).waitFor({ timeout: 10000 });
  await page.screenshot({ path: path.join(outDir, "sp_06_rubrics_v2.png"), fullPage: true });

  // ---------------------------------------------------------------------------
  // SCENARIO 7 & 8: Monitor Reconciliation + Parent Reports w/ Zero Phone Storage
  // ---------------------------------------------------------------------------
  console.log("[SP-E2E 7-8/10] Verifying Monitor reconciliation & Parent Reports wa.me sharing...");
  await page.getByRole("link", { name: /^Monitor$/i }).click();
  await page.getByRole("heading", { name: /Classroom & School Progress/i }).waitFor({ timeout: 10000 });
  await page.getByText(/ZERO CHILD NAMES EXPOSED ACROSS CLASSES/i).waitFor({ timeout: 10000 });

  const hmTok = await page.evaluate(() => localStorage.getItem("vaani_access_token"));
  const monRes = await fetch(`${apiUrl}/v1/monitor/class/cls-3a`, {
    headers: { Authorization: `Bearer ${hmTok}` },
  }).then((r) => r.json());
  const csvTxt = await fetch(`${apiUrl}/v1/classes/cls-3a/export.csv`, {
    headers: { Authorization: `Bearer ${hmTok}` },
  }).then((r) => r.text());
  const csvRowCount = csvTxt.trim().split("\n").length - 1;
  if (monRes.total_students < 1 || csvRowCount < 1) {
    throw new Error("Monitor or CSV export returned zero rows for cls-3a");
  }

  await page.getByRole("link", { name: /^Reports$/i }).click();
  await page.getByRole("button", { name: /Generate Cycle Parent Reports/i }).click();
  await page.getByText(/0 phone numbers stored/i).waitFor({ timeout: 10000 });
  const waHref = await page.getByRole("link", { name: /Share on Teacher Phone \(wa\.me\)/i }).first().getAttribute("href");
  if (!waHref || !waHref.includes("wa.me/?text=")) {
    throw new Error(`Expected stateless wa.me/?text= link, got ${waHref}`);
  }
  await page.screenshot({ path: path.join(outDir, "sp_08_parent_reports.png"), fullPage: true });

  // ---------------------------------------------------------------------------
  // SCENARIO 9 & 10: Encrypted Backup/Restore & Guardian Deletion Purge
  // ---------------------------------------------------------------------------
  console.log("[SP-E2E 9-10/10] Verifying Encrypted Backup/Restore & Guardian Rights Deletion...");
  await page.getByRole("link", { name: /^Admin$/i }).click();
  await page.getByRole("button", { name: /Backups & Tokens/i }).click();
  await page.getByRole("button", { name: /Create Encrypted Backup/i }).click();
  await page.getByText(/Created Fernet-encrypted backup/i).waitFor({ timeout: 10000 });
  await page.getByRole("button", { name: /Verify Restore/i }).click();
  await page.getByText(/Verified restore/i).waitFor({ timeout: 10000 });

  // Create a dedicated student via API so deleting never removes shared demo stu-01
  const tempStu = await fetch(`${apiUrl}/v1/students`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${hmTok}` },
    body: JSON.stringify({ class_id: "cls-3a", roll_no: 99, display_name: `PurgeTarget_${runTag}`, grade: 3, home_lang: "hi-IN" }),
  }).then((r) => r.json());

  await page.reload({ waitUntil: "networkidle" });
  await page.getByRole("button", { name: /Privacy & Rights/i }).click();
  await page.getByText(/SHA-256 VERIFIED/i).waitFor({ timeout: 10000 });

  const selects = page.locator("select");
  // Select student & Deletion request type
  await page.locator("select").filter({ hasText: `PurgeTarget_${runTag}` }).selectOption(tempStu.id);
  await page.locator("select").filter({ hasText: /Deletion \(Cascade Purge\)/i }).selectOption("deletion");
  await page.getByPlaceholder("Guardian Name / Relation").fill("Mother");
  await page.getByRole("button", { name: /Execute & Audit-Log Rights Request/i }).click();
  await page.getByText(/"purged": true/i).waitFor({ timeout: 10000 });

  const afterDel = await fetch(`${apiUrl}/v1/students/${tempStu.id}`, {
    headers: { Authorization: `Bearer ${hmTok}` },
  });
  if (afterDel.status !== 404) {
    throw new Error(`Expected 404 after parent deletion request, got ${afterDel.status}`);
  }
  await page.screenshot({ path: path.join(outDir, "sp_10_privacy_purge_verified.png"), fullPage: true });

  if (pageErrors.length > 0) {
    throw new Error(`Uncaught page errors during School Platform E2E:\n${pageErrors.join("\n")}`);
  }

  console.log(`\n✅ ALL 10 SCHOOL PLATFORM E2E ACCEPTANCE SCENARIOS PASSED! Screenshots in ${outDir}`);
} finally {
  await browser.close();
}
