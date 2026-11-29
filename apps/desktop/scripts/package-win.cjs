const path = require("node:path");
const fs = require("node:fs");
const packager = require("@electron/packager");

(async () => {
  const iconPath = path.resolve(__dirname, "../assets/icon.ico");
  const outDir = path.resolve(__dirname, "../release");
  const appPaths = await packager({
    dir: path.resolve(__dirname, ".."),
    name: "VaaniNIPUN",
    platform: "win32",
    arch: "x64",
    out: outDir,
    overwrite: true,
    asar: true,
    icon: fs.existsSync(iconPath) ? iconPath : undefined,
    ignore: [/^\/release($|\/)/, /^\/node_modules\/\.cache($|\/)/],
  });
  console.log(`[desktop] Packaged standalone Windows application -> ${appPaths[0]}`);
})();
