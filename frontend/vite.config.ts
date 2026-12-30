import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
const target = "http://127.0.0.1:8000";
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": { target, changeOrigin: true, headers: { origin: target } },
      "/ws": {
        target,
        ws: true,
        changeOrigin: true,
        headers: { origin: target },
      },
      "/health": target,
    },
  },
});
