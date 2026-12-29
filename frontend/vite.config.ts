/**
 * Vite and Vitest configuration for the dashboard UI.
 *
 * The UI talks only to the gateway (Constitution Principle II); its base URL comes from
 * the `VITE_GATEWAY_URL` environment variable (default http://localhost:8000).
 */
import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./tests/setup.ts"],
  },
});
