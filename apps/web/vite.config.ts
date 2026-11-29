import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import path from "node:path";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      "@vaani/contracts": path.resolve(__dirname, "../../packages/contracts/src/index.ts"),
      "@vaani/orf-engine": path.resolve(__dirname, "../../packages/orf-engine/src/index.ts"),
    },
  },
  server: {
    host: true,
    port: 3000,
    allowedHosts: true,
    proxy: {
      "/v1": "http://localhost:8000",
      "/healthz": "http://localhost:8000",
      "/readyz": "http://localhost:8000",
    },
  },
  build: {
    target: "es2022",
    sourcemap: false,
  },
});
