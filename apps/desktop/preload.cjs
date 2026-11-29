const { contextBridge } = require("electron");

contextBridge.exposeInMainWorld("vaaniDesktop", {
  isDesktopApp: true,
  platform: process.platform,
  version: "2.0.0",
});
