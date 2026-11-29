const fs = require("node:fs");
const path = require("node:path");

const srcDist = path.resolve(__dirname, "../../web/dist");
const destDist = path.resolve(__dirname, "../web-dist");

if (!fs.existsSync(srcDist)) {
  console.error("Missing apps/web/dist — run `npm run build` at repo root first.");
  process.exit(1);
}

fs.rmSync(destDist, { recursive: true, force: true });
fs.cpSync(srcDist, destDist, { recursive: true });
console.log(`[desktop] Synced web bundle -> ${destDist}`);
