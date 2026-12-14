import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
export default defineConfig({
  plugins: [react()],
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          charts: ["recharts"],
          framework: [
            "react",
            "react-dom",
            "react-router-dom",
            "@tanstack/react-query",
          ],
        },
      },
    },
  },
  test: { include: ["src/**/*.test.ts"] },
  server: {
    proxy: { "/api": process.env.BACKEND_ORIGIN || "http://127.0.0.1:8000" },
  },
});
