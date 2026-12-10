/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Port 5175 (plage front réservée 5173-5179). L'API Django tourne sur 8030.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5175,
    strictPort: true,
    proxy: {
      "/api": "http://localhost:8030",
      "/auth": "http://localhost:8030",
      // Développement : connexion par l'admin Django (sans CAS) et ses fichiers statiques.
      "/admin": "http://localhost:8030",
      "/static": "http://localhost:8030",
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    css: false,
  },
});
