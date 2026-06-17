import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// For the demo we serve under a custom local hostname (csra.research.app) mapped
// to 127.0.0.1 in the OS hosts file, so the address bar reads like a deployed app.
// Port 80 hides the port number. If port 80 is ever taken, change `port` to 5173
// and use http://csra.research.app:5173 instead.
export default defineConfig({
  plugins: [react()],
  server: {
    // Bind IPv4 wildcard (0.0.0.0) so 127.0.0.1 / csra.research.app resolve.
    // `host: true` binds IPv6-only (::) on Windows, which refuses IPv4 hosts.
    host: "0.0.0.0",
    port: 80,
    strictPort: false,
    allowedHosts: ["csra.research.app", "localhost", "127.0.0.1"],
  },
});
