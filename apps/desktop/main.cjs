const { app, BrowserWindow, Menu, shell, session } = require("electron");
const http = require("node:http");
const fs = require("node:fs");
const path = require("node:path");
const { spawn } = require("node:child_process");

const MIME_TYPES = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".mjs": "application/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".webmanifest": "application/manifest+json; charset=utf-8",
  ".woff2": "font/woff2",
  ".woff": "font/woff",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".ico": "image/x-icon",
};

let mainWindow = null;
let localServer = null;
let backendProc = null;
let apiPort = 8000;

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on("second-instance", () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.focus();
    }
  });
}

function checkBackendHealthy(port) {
  return new Promise((resolve) => {
    const req = http.get(`http://127.0.0.1:${port}/healthz`, { timeout: 900 }, (res) => {
      res.resume();
      resolve(res.statusCode === 200);
    });
    req.on("error", () => resolve(false));
    req.on("timeout", () => {
      req.destroy();
      resolve(false);
    });
  });
}

async function ensureOptionalPythonBackend() {
  if (await checkBackendHealthy(8000)) {
    apiPort = 8000;
    return;
  }

  const candidateRepoRoot = path.resolve(__dirname, "../..");
  const apiMainPy = path.join(candidateRepoRoot, "apps", "api", "main.py");
  if (!fs.existsSync(apiMainPy)) {
    return; // Standalone offline mode — local TS ORF engine + Dexie DB handles everything!
  }

  apiPort = 18420;
  try {
    backendProc = spawn(
      "python",
      ["-m", "uvicorn", "apps.api.main:app", "--host", "127.0.0.1", "--port", String(apiPort)],
      {
        cwd: candidateRepoRoot,
        env: {
          ...process.env,
          PYTHONPATH: `${candidateRepoRoot}${path.delimiter}${path.join(candidateRepoRoot, "packages", "engine")}`,
        },
        stdio: "ignore",
        windowsHide: true,
      }
    );
    backendProc.on("error", () => {
      backendProc = null;
    });
    for (let i = 0; i < 12; i++) {
      if (await checkBackendHealthy(apiPort)) break;
      await new Promise((r) => setTimeout(r, 250));
    }
  } catch {
    backendProc = null;
  }
}

function startLocalShellServer(webRoot) {
  return new Promise((resolve, reject) => {
    const server = http.createServer((req, res) => {
      const parsed = new URL(req.url || "/", "http://127.0.0.1");
      const pathname = decodeURIComponent(parsed.pathname);

      // Proxy /v1, /healthz, /readyz to local FastAPI if running; otherwise return clean 503 JSON for instant local engine fallback
      if (
        pathname.startsWith("/v1/") ||
        pathname === "/v1" ||
        pathname === "/healthz" ||
        pathname === "/readyz"
      ) {
        const proxyReq = http.request(
          {
            hostname: "127.0.0.1",
            port: apiPort,
            path: req.url,
            method: req.method,
            headers: { ...req.headers, host: `127.0.0.1:${apiPort}` },
            timeout: 2500,
          },
          (proxyRes) => {
            res.writeHead(proxyRes.statusCode || 502, proxyRes.headers);
            proxyRes.pipe(res);
          }
        );
        proxyReq.on("error", () => {
          res.writeHead(503, { "Content-Type": "application/json; charset=utf-8" });
          res.end(JSON.stringify({ detail: "Local standalone mode active (offline engine)" }));
        });
        req.pipe(proxyReq);
        return;
      }

      const safeRel = pathname.replace(/^\/+/, "");
      let targetFile = path.resolve(webRoot, safeRel || "index.html");
      if (!targetFile.startsWith(path.resolve(webRoot))) {
        res.writeHead(403);
        res.end("Forbidden");
        return;
      }

      if (!fs.existsSync(targetFile) || fs.statSync(targetFile).isDirectory()) {
        // SPA client-side route fallback (/languages, /multigrade, /assess/ready, /roster, /docs/*)
        targetFile = path.join(webRoot, "index.html");
      }

      const ext = path.extname(targetFile).toLowerCase();
      const mime = MIME_TYPES[ext] || "application/octet-stream";
      res.writeHead(200, {
        "Content-Type": mime,
        "Cache-Control": ext === ".html" || ext === ".json" ? "no-cache" : "public, max-age=3600",
      });
      fs.createReadStream(targetFile).pipe(res);
    });

    server.listen(0, "127.0.0.1", () => {
      const addr = server.address();
      resolve({ server, port: addr.port });
    });
    server.on("error", reject);
  });
}

function buildDesktopMenu(shellOrigin) {
  const nav = (route) => {
    if (mainWindow) {
      mainWindow.loadURL(`${shellOrigin}${route}`);
    }
  };
  const template = [
    {
      label: "Classroom",
      submenu: [
        { label: "Classroom Brief", accelerator: "CmdOrCtrl+1", click: () => nav("/") },
        { label: "Reading Observation Studio", accelerator: "CmdOrCtrl+2", click: () => nav("/assess/ready") },
        { label: "Multigrade Hub", accelerator: "CmdOrCtrl+3", click: () => nav("/multigrade") },
        { label: "Roster, Spot Check & Drill", accelerator: "CmdOrCtrl+4", click: () => nav("/roster") },
        { label: "18 Indian Languages", accelerator: "CmdOrCtrl+5", click: () => nav("/languages") },
        { label: "Docs & Misc", accelerator: "CmdOrCtrl+6", click: () => nav("/docs/nipun") },
        { type: "separator" },
        {
          label: "Print / Save Observation PDF",
          accelerator: "CmdOrCtrl+P",
          click: () => mainWindow?.webContents.print(),
        },
        { type: "separator" },
        { role: "quit" },
      ],
    },
    {
      label: "View",
      submenu: [
        { role: "reload" },
        { role: "forceReload" },
        { type: "separator" },
        { role: "resetZoom" },
        { role: "zoomIn" },
        { role: "zoomOut" },
        { type: "separator" },
        { role: "togglefullscreen" },
        { role: "toggleDevTools" },
      ],
    },
  ];
  Menu.setApplicationMenu(Menu.buildFromTemplate(template));
}

app.whenReady().then(async () => {
  session.defaultSession.setPermissionRequestHandler((_wc, permission, callback) => {
    if (permission === "media" || permission === "clipboard-sanitized-write") {
      callback(true);
      return;
    }
    callback(false);
  });

  await ensureOptionalPythonBackend();

  const bundledWeb = path.join(__dirname, "web-dist");
  const fallbackRepoWeb = path.resolve(__dirname, "../web/dist");
  const webRoot = fs.existsSync(bundledWeb) ? bundledWeb : fallbackRepoWeb;

  const { server, port } = await startLocalShellServer(webRoot);
  localServer = server;
  const shellOrigin = `http://127.0.0.1:${port}`;

  buildDesktopMenu(shellOrigin);

  const iconPath = path.join(__dirname, "assets", "icon.ico");
  mainWindow = new BrowserWindow({
    width: 1400,
    height: 900,
    minWidth: 960,
    minHeight: 640,
    title: "VaaniNIPUN — Multilingual Classroom Reading Studio",
    backgroundColor: "#F7F5F0",
    icon: fs.existsSync(iconPath) ? iconPath : undefined,
    webPreferences: {
      preload: path.join(__dirname, "preload.cjs"),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    shell.openExternal(url);
    return { action: "deny" };
  });

  if (process.argv.includes("--smoke-test")) {
    mainWindow.webContents.once("did-finish-load", () => {
      console.log(`[desktop-smoke] Loaded ${shellOrigin} cleanly.`);
      setTimeout(() => app.quit(), 600);
    });
  }

  await mainWindow.loadURL(shellOrigin);
});

app.on("window-all-closed", () => {
  if (localServer) localServer.close();
  if (backendProc) {
    try {
      backendProc.kill();
    } catch {
      // ignore
    }
  }
  app.quit();
});
