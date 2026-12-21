// Agency hub (מרכז סוכנות) inside IDEA OS — replaces the ChatGPT Sites
// hub. Reads the same authenticated IDEA OS APIs the Sites bridge used
// (clients/projects/tasks/finance/calendar/files), so data stays in its
// original sources and nothing depends on ChatGPT.
(function () {
  const root = document.getElementById("agency-root");
  const meta = document.getElementById("agency-meta");
  if (!root) return;
  const API = "/api/v1";
  function el(tag, cls, text) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  async function get(path) {
    const r = await fetch(API + path, { credentials: "include" });
    if (!r.ok) throw new Error(path + " " + r.status);
    return r.json();
  }
  const ils = (v) =>
    v == null ? "—" : "₪" + Number(v).toLocaleString("he-IL", { maximumFractionDigits: 0 });
  const when = (s) => {
    const d = new Date(s);
    return isNaN(d) ? String(s || "") : d.toLocaleString("he-IL", { day: "numeric", month: "numeric", hour: "2-digit", minute: "2-digit" });
  };
  function section(title, rows) {
    const box = el("section", "agency-box");
    box.append(el("h3", "agency-box-title", title));
    if (!rows.length) box.append(el("p", "agency-detail", "אין נתונים."));
    for (const row of rows) box.append(row);
    return box;
  }
  function line(main, sub, href) {
    const row = el("div", "agency-row");
    if (href) {
      const a = el("a", "agency-main", main);
      a.href = href; a.target = "_blank"; a.rel = "noopener";
      row.append(a);
    } else row.append(el("span", "agency-main", main));
    if (sub) row.append(el("span", "agency-detail", sub));
    return row;
  }
  async function load() {
    root.replaceChildren(el("p", "agency-detail", "טוען…"));
    const now = new Date();
    const in14 = new Date(now.getTime() + 14 * 864e5);
    const q = `?time_min=${encodeURIComponent(now.toISOString())}&time_max=${encodeURIComponent(in14.toISOString())}`;
    const [clients, projects, tasks, cash, events, files] = await Promise.allSettled([
      get("/clients"), get("/projects"), get("/tasks"),
      get("/finance/cash-flow"), get("/calendar/events" + q), get("/files"),
    ]);
    const val = (r, d) => (r.status === "fulfilled" ? r.value : d);
    const cl = val(clients, []), pr = val(projects, []), ta = val(tasks, []);
    const cf = val(cash, null), ev = val(events, []), fi = val(files, []);
    const open = ta.filter((t) => t.status !== "done");
    const failed = [clients, projects, tasks, cash, events, files].filter((r) => r.status === "rejected").length;
    if (meta) meta.textContent =
      `עודכן ${new Date().toLocaleTimeString("he-IL", { hour: "2-digit", minute: "2-digit" })} · מקור: IDEA OS` +
      (failed ? ` · ${failed} מקורות לא נטענו` : "");
    const cards = el("div", "agency-cards");
    for (const [label, value] of [
      ["לקוחות", cl.length], ["פרויקטים", pr.length],
      ["משימות פתוחות", open.length], ["פגישות ב־14 יום", ev.length],
      ["יתרה נוכחית", cf ? ils(cf.current_balance) : "—"],
      ["יתרה צפויה סוף חודש", cf ? ils(cf.projected_end_of_month_balance) : "—"],
    ]) {
      const card = el("div", "agency-card");
      card.append(el("div", "agency-card-value", String(value)), el("div", "agency-detail", label));
      cards.append(card);
    }
    root.replaceChildren(
      cards,
      section("לקוחות", cl.map((c) => line(c.name, [c.phone, c.email].filter(Boolean).join(" · ")))),
      section("פרויקטים וליווי", pr.map((p) => line(p.name, [p.client_name, p.last_task_title].filter(Boolean).join(" · ")))),
      section("משימות פתוחות", open.slice(0, 30).map((t) =>
        line(t.title, t.due_at ? "יעד " + when(t.due_at) : ""))),
      section("פגישות קרובות", ev.slice(0, 20).map((e) => line(e.summary, when(e.start), e.html_link))),
      section("מסמכים אחרונים", fi.slice(0, 20).map((f) => line(f.name, when(f.modified_time), f.web_view_link))),
    );
  }
  document.querySelectorAll('[data-nav="agency"]').forEach((n) => n.addEventListener("click", load));
  const btn = document.getElementById("agency-refresh-btn");
  if (btn) btn.addEventListener("click", load);
})();
