import { API_URL } from "./client";

/**
 * Polls the backend health endpoint on startup and shows a non-blocking banner
 * if the server is waking up from a cold start (e.g., on Render).
 */
export async function wakeServer() {
  const banner = document.createElement("div");
  banner.textContent = "Waking up the server, this can take about a minute…";
  banner.style.cssText =
    "position:fixed;top:0;left:0;right:0;padding:12px;text-align:center;background:#fff3cd;color:#664d03;z-index:9999";

  // Show only if the server is slow to respond
  const timer = setTimeout(() => document.body.appendChild(banner), 3000);

  for (let i = 0; i < 30; i++) {
    try {
      const res = await fetch(`${API_URL}/health`, { signal: AbortSignal.timeout(10000) });
      if (res.ok) {
        const data = await res.json();
        if (data?.ok === true || data?.status === "ok") {
          clearTimeout(timer);
          banner.remove();
          return true;
        }
      }
    } catch {
      // Retry until the backend finishes waking up
    }
    await new Promise((r) => setTimeout(r, 3000));
  }

  clearTimeout(timer);
  banner.textContent = "The server isn't responding. Please refresh and try again.";
  if (!banner.isConnected) document.body.appendChild(banner);
  return false;
}
