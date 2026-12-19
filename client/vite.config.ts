import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// https://vite.dev/config/
export default defineConfig({
  // Relative asset paths: the build is served by FastAPI at https://wobbly/
  // and loaded from the Capacitor WebView (capacitor://localhost).
  base: "./",
  plugins: [react()],
  server: {
    proxy: {
      // Local dev against the fake backend (see server/README.md, port 8431).
      "/api": "http://localhost:8431",
    },
  },
});
