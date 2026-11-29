import fs from "node:fs";
import path from "node:path";
import { spawn, execSync } from "node:child_process";
import { chromium } from "playwright-core";

const dst = path.resolve(process.cwd(), "docs", "screenshots");
fs.mkdirSync(dst, { recursive: true });

const src = path.resolve(process.cwd(), "data", "e2e_screenshots");
if (fs.existsSync(src)) {
  for (const f of fs.readdirSync(src)) {
    if (f.endsWith(".png")) {
      fs.copyFileSync(path.join(src, f), path.join(dst, f));
    }
  }
}

async function waitForHttp(url) {
  for (let i = 0; i < 45; i += 1) {
    try {
      const r = await fetch(url);
      if (r.ok) return;
    } catch {
      // retry
    }
    await new Promise((r) => setTimeout(r, 300));
  }
  throw new Error(`Timeout waiting for ${url}`);
}

const api = spawn(
  "python",
  ["-m", "uvicorn", "apps.api.main:app", "--host", "127.0.0.1", "--port", "8892"],
  { stdio: "pipe", env: { ...process.env, PYTHONPATH: "packages/engine;." } }
);
const web = spawn(
  process.execPath,
  [path.resolve("node_modules/vite/bin/vite.js"), "--host", "127.0.0.1", "--port", "3392", "--strictPort"],
  { cwd: path.resolve("apps/web"), stdio: "pipe", env: { ...process.env, API_PROXY_TARGET: "http://127.0.0.1:8892" } }
);

try {
  await waitForHttp("http://127.0.0.1:8892/readyz");
  await waitForHttp("http://127.0.0.1:3392/");

  const exe = [
    "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
    "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
  ].find((p) => fs.existsSync(p));

  const browser = await chromium.launch({ executablePath: exe, headless: true });
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 960 }, deviceScaleFactor: 2 });
  const page = await ctx.newPage();

  await page.goto("http://127.0.0.1:3392/assess/ready", { waitUntil: "networkidle" });
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(300);
  await page.screenshot({ path: path.join(dst, "voice_01_ready_and_voice_dock.png"), fullPage: true });

  await page.getByRole("button", { name: /Open Calm Child Sheet/i }).click();
  await page.waitForTimeout(350);
  await page.screenshot({ path: path.join(dst, "voice_02_calm_child_reading_sheet.png"), fullPage: true });

  await page.getByRole("button", { name: /Preview Sample Demo Instead|Play Sample Demo Reading/i }).first().click();
  await page.getByText(/Ask Aloud & Mark Understanding/i).waitFor({ timeout: 15000 });
  await page.screenshot({ path: path.join(dst, "voice_03_oral_understanding_check.png"), fullPage: true });

  const btns = page.getByRole("button", { name: /✓ Understood/i });
  const count = await btns.count();
  for (let i = 0; i < Math.min(3, count); i += 1) {
    await btns.nth(i).click();
  }
  await page.getByRole("button", { name: /Continue to Teacher Observation Review/i }).click();
  await page.getByText(/WORD EVIDENCE & 1-TAP OVERRIDE/i).waitFor({ timeout: 10000 });
  await page.screenshot({ path: path.join(dst, "voice_04_word_evidence_and_voice_override.png"), fullPage: true });

  await browser.close();
  console.log("Screenshots ready in docs/screenshots:", fs.readdirSync(dst));
} finally {
  try { execSync(`taskkill /PID ${web.pid} /T /F`, { stdio: "ignore" }); } catch {}
  try { execSync(`taskkill /PID ${api.pid} /T /F`, { stdio: "ignore" }); } catch {}
}
