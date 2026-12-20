import fs from "node:fs";
import path from "node:path";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// Simple helper plugin so the React app can fetch /data/*.json from ../data/
function serveChronoGraphData() {
  const dataDir = path.resolve(import.meta.dirname, "..", "data");

  return {
    name: "serve-chronograph-data",
    configureServer(server) {
      server.middlewares.use("/data", (req, res, next) => {
        const cleanName = path.basename((req.url || "").split("?")[0]);
        const filePath = path.join(dataDir, cleanName);
        if (!cleanName.endsWith(".json") || !fs.existsSync(filePath)) return next();
        res.setHeader("Content-Type", "application/json");
        fs.createReadStream(filePath).pipe(res);
      });
    },
    closeBundle() {
      const outDataDir = path.resolve(import.meta.dirname, "dist", "data");
      if (!fs.existsSync(dataDir)) return;
      fs.mkdirSync(outDataDir, { recursive: true });
      for (const file of fs.readdirSync(dataDir)) {
        if (file.endsWith(".json")) {
          fs.copyFileSync(path.join(dataDir, file), path.join(outDataDir, file));
        }
      }
    },
  };
}

export default defineConfig({
  plugins: [react(), tailwindcss(), serveChronoGraphData()],
  server: {
    port: 3000,
  },
});
