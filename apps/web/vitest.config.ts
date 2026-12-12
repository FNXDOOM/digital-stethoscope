import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import path from "path";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./tests/setup.ts"],
    // Exclude Playwright E2E tests — run those with: npm run test:e2e
    exclude: ["**/tests/e2e/**", "**/node_modules/**"],
    include: ["**/tests/**/*.{test,spec}.{ts,tsx}", "!**/tests/e2e/**"],
  },
  resolve: {
    alias: { "@": path.resolve(__dirname, "./") },
  },
});
