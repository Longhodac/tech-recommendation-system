// Shows a friendly page when the computer running the feed can't be reached.
const OFFLINE = `<!DOCTYPE html><html lang="en"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Did you know</title>
<body style="margin:0;height:100dvh;display:grid;place-content:center;gap:16px;padding:32px;box-sizing:border-box;background:#101112;color:#f7f4ec;font:17px/1.5 system-ui">
<h1 style="margin:0;font-size:26px">Can’t reach your computer</h1><p style="margin:0">Check that it’s awake, the feed is running, and Tailscale is on for both devices.</p>
<button onclick="location.reload()" style="font:inherit;font-weight:600;min-height:46px;border:0;border-radius:23px;background:#f7f4ec;color:#101112">Try again</button>`;
addEventListener("install", () => skipWaiting());
addEventListener("activate", e => e.waitUntil(clients.claim()));
addEventListener("fetch", e => {
  if (e.request.mode !== "navigate") return;
  const page = () => new Response(OFFLINE, { headers: { "Content-Type": "text/html; charset=utf-8" } });
  e.respondWith(fetch(e.request).then(r => r.status >= 502 ? page() : r, page));
});
