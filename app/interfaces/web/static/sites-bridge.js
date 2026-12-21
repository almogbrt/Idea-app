/* Owner-only, same-origin API transport. No provider token leaves IDEA OS. */
(() => {
  "use strict";
  const SITE = "https://idea-agency-hub.flowerylemon16.chatgpt.site";
  const TYPE = "idea-os-bridge-v1";
  const MAX_BYTES = 2 * 1024 * 1024;
  const ID = "[0-9a-f]{24}";
  const UUID = "[0-9a-fA-F-]{36}";
  const READS = [
    /^\/clients(?:\/[0-9a-fA-F-]{36})?$/,
    /^\/(?:projects|tasks|thoughts|files|notifications)$/,
    /^\/dashboard\/(?:summary|activity)$/,
    /^\/trello\/(?:board|status)$/,
    /^\/calendar\/events$/,
    /^\/finance\/cash-flow(?:\/(?:forecast|daily))?$/,
    /^\/growth\/(?:programs|campaigns|leads|services|deals|expenses|collections|funnel)$/,
    /^\/growth\/programs\/[0-9a-fA-F-]{36}\/(?:kpis|charts|targets|budget|reviews)$/,
    /^\/whatsapp\/inbox$/,
  ];
  // No arbitrary DELETE, auth, chat, internal, message-send or share routes.
  const WRITES = [
    ["POST", /^\/(?:clients|projects|calendar\/events|files|trello\/tasks)$/],
    ["PATCH", new RegExp(`^/clients/${UUID}$`)],
    ["PATCH", new RegExp(`^/projects/${UUID}/(?:type|client)$`)],
  ];
  WRITES.push(["UPLOAD", new RegExp(`^/clients/${UUID}/attachments$`)]);
  WRITES.push(["DOWNLOAD", new RegExp(`^/clients/${UUID}/attachments/${UUID}$`)]);
  WRITES.push(["PATCH", new RegExp(`^/trello/cards/${ID}$`)]);
  WRITES.push(["PATCH", new RegExp(`^/trello/cards/${ID}/items/${ID}$`)]);
  WRITES.push(["POST", new RegExp(`^/sites/projects/trello/${ID}/remove$`)]);
  WRITES.push(["POST", new RegExp(`^/sites/projects/native/${UUID}/remove$`)]);
  const QUERY = new Set(["time_min", "time_max", "limit", "today", "program_id", "status", "max_results"]);
  let ready = false;
  let disconnected = false;
  let session = "";
  let peer = null;
  let writing = false;
  const receipts = new Map();
  const status = document.getElementById("status");
  const signin = document.getElementById("signin");
  const retry = document.getElementById("retry");

  function allowed(method, path) {
    if (typeof path !== "string" || !path.startsWith("/") || path.startsWith("//")) {
      return false;
    }
    if (path.split("?", 1)[0].includes("%") || path.includes("\\") || path.includes("#")) return false;
    const url = new URL(path, window.location.origin);
    if (url.origin !== window.location.origin) return false;
    if ([...url.searchParams.keys()].some((key) => !QUERY.has(key))) return false;
    if (method === "GET") return READS.some((rule) => rule.test(url.pathname));
    return !url.search && WRITES.some(([verb, rule]) => method === verb && rule.test(path));
  }
  function reply(target, value) {
    target.postMessage({ type: TYPE, session, ...value }, SITE);
  }
  async function authenticate() {
    try {
      const response = await fetch("/api/v1/auth/google/me", {
        credentials: "same-origin", cache: "no-store", redirect: "error",
      });
      if (!response.ok) throw new Error("signin");
      ready = true;
      signin.hidden = true;
      retry.hidden = true;
      status.textContent = window.opener
        ? "מחוברת לחשבון שלך. אפשר לחזור לאתר IDEA."
        : "פתח את החיבור מתוך אתר IDEA כדי להתחיל.";
    } catch {
      ready = false;
      status.textContent = "נדרשת כניסה לחשבון הבעלים. לאחר הכניסה, פתח שוב את החיבור מהאתר.";
      signin.hidden = false;
      retry.hidden = false;
    }
  }
  window.addEventListener("message", async (event) => {
    if (disconnected || event.origin !== SITE || !window.opener || event.source !== window.opener) {
      return;
    }
    const message = event.data;
    if (!message || message.type !== TYPE || typeof message.session !== "string"
        || !/^[0-9a-f-]{36}$/.test(message.session)) return;
    if (message.action === "hello") {
      if (!ready) { reply(event.source, { action: "signin-required", session: message.session }); return; }
      if (peer && session !== message.session) return;
      peer = event.source;
      session = message.session;
      reply(peer, { action: "ready" });
      return;
    }
    if (!ready || event.source !== peer || message.session !== session) return;
    const { id, method, path, body } = message;
    if (typeof id !== "string" || !/^[0-9a-f-]{36}$/.test(id)) return;
    if (!allowed(method, path)) {
      reply(peer, { id, ok: false, status: 403, error: "פעולה זו אינה זמינה בחיבור." });
      return;
    }
    if (receipts.has(id)) { reply(peer, receipts.get(id)); return; }
    if (receipts.size >= 500) {
      reply(peer, { id, ok: false, status: 429, error: "יש לנתק ולחבר מחדש את החלון." });
      return;
    }
    if (writing) {
      reply(peer, { id, ok: false, status: 409, error: "יש להמתין לסיום הפעולה הקודמת." });
      return;
    }
    if (method === "UPLOAD" && (!(body?.file instanceof Blob)
        || body.file.size > 20 * 1024 * 1024)) {
      reply(peer, { id, ok: false, status: 413, error: "יש לבחור קובץ עד 20MB." });
      return;
    }
    let encoded;
    try { encoded = body === undefined ? undefined : (method === "UPLOAD" ? undefined : JSON.stringify(body)); }
    catch { return; }
    if (encoded && new TextEncoder().encode(encoded).length > MAX_BYTES) {
      reply(peer, { id, ok: false, status: 413, error: "הבקשה גדולה מדי." });
      return;
    }
    const pending = { id, ok: false, status: 409, error: "פעולה זו כבר נשלחה; אין לשלוח שוב." };
    if (method !== "GET" && method !== "DOWNLOAD") receipts.set(id, pending); // Before fetch: an uncertain write is never blindly replayed.
    if (method !== "GET" && method !== "DOWNLOAD") writing = true;
    try {
      let payload = encoded;
      if (method === "UPLOAD") {
        payload = new FormData();
        payload.append("file", body.file, body.file.name || "attachment");
      }
      const response = await fetch(`/api/v1${path}`, {
        method: method === "UPLOAD" ? "POST" : method === "DOWNLOAD" ? "GET" : method, credentials: "same-origin", cache: "no-store", redirect: "error",
        headers: method === "UPLOAD" ? {} : { "Content-Type": "application/json" },
        body: method === "GET" || method === "DOWNLOAD" ? undefined : payload,
      });
      const content = response.status === 204 ? null
        : method === "DOWNLOAD" && response.ok ? await response.blob() : await response.json();
      const result = response.ok
        ? { id, ok: true, status: response.status, data: content }
        : { id, ok: false, status: response.status, error: "הפעולה לא הושלמה במערכת המקור." };
      if (response.status === 401) { ready = false; signin.hidden = false; }
      if (method !== "GET" && method !== "DOWNLOAD") receipts.set(id, result);
      reply(peer, result);
    } catch {
      const result = { id, ok: false, status: 502,
        error: "לא ניתן לאמת אם הפעולה הושלמה. בדוק את מערכת המקור לפני ניסיון נוסף." };
      if (method !== "GET" && method !== "DOWNLOAD") receipts.set(id, result);
      reply(peer, result);
    } finally { writing = false; }
  });
  retry.addEventListener("click", authenticate);
  document.getElementById("disconnect").addEventListener("click", () => {
    disconnected = true;
    ready = false;
    if (peer) reply(peer, { action: "disconnected" });
    peer = null;
    window.close();
    status.textContent = "החיבור נותק. אפשר לסגור את החלון.";
  });
  authenticate();
})();
