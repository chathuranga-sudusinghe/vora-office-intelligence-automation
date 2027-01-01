import { existsSync } from "node:fs";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Sign-in files with their own coverage minimums. Vitest ignores a missing file, so a renamed or
// removed file stops here.
const securityFiles = [
  "src/App.tsx",
  "src/api/auth.ts",
  "src/auth/AuthContext.tsx",
  "src/auth/context.ts",
  "src/auth/useAuth.ts",
  "src/components/AuthViews.tsx",
];
for (const file of securityFiles) {
  if (!existsSync(new URL(file, import.meta.url))) {
    throw new Error(`Update securityFiles in vite.config.ts: ${file} does not exist`);
  }
}

// The backend CORS allowlist contains http://localhost:3000, so the dev server
// runs there instead of Vite's default 5173. strictPort makes a port clash fail
// loudly rather than silently moving to an origin the backend would reject.
export default defineConfig({
  plugins: [react()],
  server: {
    host: "localhost",
    port: 3000,
    strictPort: true,
  },
  preview: {
    port: 3000,
    strictPort: true,
  },
  test: {
    environment: "jsdom",
    globals: false,
    setupFiles: ["./src/test/setup.ts"],
    css: false,
    // Measured on 2027-01-01. Raise the minimums over time, and never lower them only to make
    // CI pass. https://vitest.dev/config/coverage
    coverage: {
      include: ["src/**/*.{ts,tsx}"],
      exclude: ["src/test/**", "src/**/*.test.{ts,tsx}", "src/**/*.d.ts"],
      reporter: ["text"],
      thresholds: {
        statements: 81,
        branches: 79,
        functions: 90,
        lines: 83,
        // Sign-in. The goal is 95.
        [`{${securityFiles.join(",")},src/auth/**}`]: {
          statements: 76,
          branches: 68,
          functions: 88,
          lines: 80,
        },
      },
    },
  },
});
