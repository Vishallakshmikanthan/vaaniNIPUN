import path from "node:path";
import { spawn, execSync } from "node:child_process";

const API_PORT = process.env.E2E_API_PORT || "8891";
const WEB_PORT = process.env.E2E_WEB_PORT || "3391";
const API_URL = `http://127.0.0.1:${API_PORT}`;
const BASE_URL = `http://127.0.0.1:${WEB_PORT}`;

async function waitForHttp(url, timeoutMs = 25000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const res = await fetch(url);
      if (res.ok) return;
    } catch {
      // retry
    }
    await new Promise((r) => setTimeout(r, 350));
  }
  throw new Error(`Timed out waiting for ${url}`);
}

function killTree(proc) {
  if (!proc || !proc.pid) return;
  try {
    if (process.platform === "win32") {
      execSync(`taskkill /PID ${proc.pid} /T /F`, { stdio: "ignore" });
    } else {
      proc.kill("SIGTERM");
    }
  } catch {
    // ignore already exited
  }
}

function runNodeScript(scriptPath) {
  return new Promise((resolve, reject) => {
    const child = spawn(process.execPath, [scriptPath], {
      stdio: "inherit",
      env: { ...process.env, BASE_URL, API_URL },
    });
    child.on("exit", (code) => {
      if (code === 0) resolve();
      else reject(new Error(`${scriptPath} exited with code ${code}`));
    });
  });
}

console.log(`[Runner] Starting FastAPI backend on ${API_URL}...`);
const apiProc = spawn(
  "python",
  ["-m", "uvicorn", "apps.api.main:app", "--host", "127.0.0.1", "--port", API_PORT],
  {
    stdio: "pipe",
    env: { ...process.env, PYTHONPATH: "packages/engine;." },
  }
);

const viteBin = path.resolve(process.cwd(), "node_modules", "vite", "bin", "vite.js");
console.log(`[Runner] Starting Vite web server on ${BASE_URL} (proxying -> ${API_URL})...`);
const webProc = spawn(
  process.execPath,
  [viteBin, "--host", "127.0.0.1", "--port", WEB_PORT, "--strictPort"],
  {
    cwd: path.resolve(process.cwd(), "apps", "web"),
    stdio: "pipe",
    env: { ...process.env, API_PROXY_TARGET: API_URL },
  }
);

try {
  await waitForHttp(`${API_URL}/readyz`);
  console.log(`[Runner] FastAPI ${API_URL}/readyz healthy.`);
  await waitForHttp(`${BASE_URL}/`);
  console.log(`[Runner] Vite ${BASE_URL}/ healthy.`);

  console.log("\n=== Running Core Route & Reading Flow Suite (e2e_playwright_verify.mjs) ===");
  await runNodeScript("scripts/e2e_playwright_verify.mjs");

  console.log("\n=== Running School Platform 10-Scenario Acceptance Suite (e2e_school_platform_acceptance.mjs) ===");
  await runNodeScript("scripts/e2e_school_platform_acceptance.mjs");

  console.log("\n🎉 BOTH PLAYWRIGHT E2E SUITES PASSED CLEANLY!");
} finally {
  killTree(webProc);
  killTree(apiProc);
}
