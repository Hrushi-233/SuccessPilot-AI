import { defineConfig } from "@playwright/test";
import { existsSync } from "node:fs";
const edge = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const windows = process.platform === "win32";
export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  timeout: 90000,
  use: {
    baseURL: "http://127.0.0.1:5179",
    launchOptions: existsSync(edge) ? { executablePath: edge } : {},
  },
  webServer: [
    {
      command: windows
        ? ".venv\\Scripts\\python.exe -m scripts.e2e_server"
        : "python -m scripts.e2e_server",
      cwd: "..",
      url: "http://127.0.0.1:8079/api/health",
      timeout: 180000,
    },
    {
      command: "npm run dev -- --port 5179 --strictPort",
      url: "http://127.0.0.1:5179",
      env: { BACKEND_ORIGIN: "http://127.0.0.1:8079" },
      timeout: 90000,
    },
  ],
});
