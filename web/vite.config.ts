import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// dev: the rust api runs on :8787 (veripaper serve)
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { "/api": "http://127.0.0.1:8787" } },
});
