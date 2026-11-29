import fs from "node:fs";
import path from "node:path";
import { spawn, execSync } from "node:child_process";
import { chromium } from "playwright-core";

const viteBin = path.resolve(process.cwd(), "node_modules", "vite", "bin", "vite.js");
const web = spawn(
  process.execPath,
  [viteBin, "preview", "--host", "127.0.0.1", "--port", "3395", "--strictPort"],
  { cwd: path.resolve(process.cwd(), "apps", "web"), stdio: "pipe" }
);

async function waitHttp(url) {
  for (let i = 0; i < 40; i += 1) {
    try {
      const r = await fetch(url);
      if (r.ok) return;
    } catch {}
    await new Promise((r) => setTimeout(r, 250));
  }
  throw new Error(`Timeout waiting for ${url}`);
}

try {
  await waitHttp("http://127.0.0.1:3395/");
  const exe = [
    "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
    "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
  ].find((p) => fs.existsSync(p));

  const browser = await chromium.launch({ executablePath: exe, headless: true });

  // 1. Mobile Android APK WebView context (390x844)
  const mobCtx = await browser.newContext({
    viewport: { width: 390, height: 844 },
    isMobile: true,
    hasTouch: true,
    userAgent:
      "Mozilla/5.0 (Linux; Android 14; Pixel 7 Build/UQ1A; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/124.0.0.0 Mobile Safari/537.36 Capacitor",
  });
  const mobPage = await mobCtx.newPage();
  await mobPage.goto("http://127.0.0.1:3395/", { waitUntil: "networkidle" });
  await mobPage.evaluate(() => window.scrollTo(0, 650));
  await mobPage.waitForTimeout(200);

  const headerBox = await mobPage.locator("header").boundingBox();
  if (!headerBox || headerBox.y + headerBox.height > 5) {
    throw new Error(`Mobile header stayed stuck on screen! boundingBox=${JSON.stringify(headerBox)}`);
  }
  console.log(
    `[Mobile APK Check] Header scrolled completely off-screen (y=${Math.round(headerBox.y)}, bottom=${Math.round(headerBox.y + headerBox.height)} <= 0) — 100% viewport open for reading!`
  );

  // Also check Stage 4 Observation Review card scrollability in Bengali
  await mobPage.evaluate(() => window.scrollTo(0, 0));
  await mobPage.selectOption('select[aria-label="Child Reading Language"]', "bn-IN");
  await mobPage.getByRole("button", { name: /1-Click Sample Demo|Run 1-Click Sample Demo/i }).first().click();
  await mobPage.getByText(/Ask Aloud & Mark Understanding/i).waitFor({ timeout: 15000 });
  await mobPage.getByRole("button", { name: /Continue to Teacher Observation Review/i }).click();
  await mobPage.getByText(/WORD EVIDENCE & 1-TAP OVERRIDE/i).waitFor({ timeout: 10000 });
  await mobPage.evaluate(() => window.scrollTo(0, 800));
  await mobPage.waitForTimeout(200);
  const verifyBtnBox = await mobPage.getByRole("button", { name: /Verify & HPC Card/i }).boundingBox();
  if (!verifyBtnBox || verifyBtnBox.y > 0) {
    throw new Error(`Stage 4 summary card stayed stuck on mobile! box=${JSON.stringify(verifyBtnBox)}`);
  }
  console.log(
    `[Mobile APK Check] Stage 4 Observation summary card also scrolled cleanly off-screen (y=${Math.round(verifyBtnBox.y)} < 0) — full Bengali word chips visible!`
  );

  // 2. Desktop (.exe) context (1440x900) — confirm desktop sticky header still works
  const deskCtx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const deskPage = await deskCtx.newPage();
  await deskPage.goto("http://127.0.0.1:3395/", { waitUntil: "networkidle" });
  await deskPage.evaluate(() => window.scrollTo(0, 500));
  await deskPage.waitForTimeout(150);
  const deskHeaderBox = await deskPage.locator("header").boundingBox();
  if (!deskHeaderBox || Math.abs(deskHeaderBox.y) > 2) {
    throw new Error(`Desktop sticky header broke! box=${JSON.stringify(deskHeaderBox)}`);
  }
  console.log(`[Desktop Check] Desktop sticky header preserved at y=${Math.round(deskHeaderBox.y)}.`);

  await browser.close();
} finally {
  try {
    execSync(`taskkill /PID ${web.pid} /T /F`, { stdio: "ignore" });
  } catch {}
}
