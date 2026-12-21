// GROWTH module UI — stage 1: growth programs, campaigns and leads (CRM).
//
// Kept out of app.js on purpose. It reuses app.js's globals (`apiFetch`,
// `escapeHtml`) and the existing design classes (panels, .btn, .modal,
// .modal-card), and adds only growth-specific styles in growth.css.
// app.js calls `window.GrowthModule.open()` when the "צמיחה" nav item is used.

(function () {
  "use strict";

  const API = "/growth";

  const STATUS_LABELS = {
    new: "חדש",
    contacted: "נוצר קשר",
    relevant: "רלוונטי",
    meeting_scheduled: "נקבעה פגישה",
    meeting_held: "התקיימה פגישה",
    proposal_sent: "נשלחה הצעה",
    negotiation: "משא ומתן",
    won: "נסגר",
    lost: "אבד",
    not_relevant: "לא רלוונטי",
  };
  const FUNNEL_STATUSES = [
    "new",
    "contacted",
    "relevant",
    "meeting_scheduled",
    "meeting_held",
    "proposal_sent",
    "negotiation",
    "won",
  ];
  const QUALITY_LABELS = { unknown: "לא הוערך", low: "נמוכה", medium: "בינונית", high: "גבוהה" };
  const SOURCE_LABELS = {
    paid: "ממומן",
    organic: "אורגני",
    referral: "הפניה",
    direct: "ישיר",
    other: "אחר",
  };
  const CHANNEL_LABELS = {
    meta: "Meta (פייסבוק/אינסטגרם)",
    google: "Google",
    instagram_organic: "אינסטגרם אורגני",
    facebook_organic: "פייסבוק אורגני",
    whatsapp: "WhatsApp",
    referral: "הפניה",
    other: "אחר",
  };
  const CAMPAIGN_STATUS_LABELS = {
    planned: "מתוכנן",
    active: "פעיל",
    paused: "מושהה",
    ended: "הסתיים",
  };
  const PROGRAM_STATUS_LABELS = { draft: "טיוטה", active: "פעילה", closed: "סגורה" };
  const ACTIVITY_LABELS = {
    call: "שיחה",
    message: "הודעה",
    meeting: "פגישה",
    proposal: "הצעה",
    note: "הערה",
  };
  const PAGE_SIZE = 50;

  // Extension points used by growth-deals.js (stage 2) — keeps each stage in
  // its own file while sharing one shell, one modal and one set of helpers.
  const extraTabs = [];
  const leadDetailHooks = [];

  const state = {
    initialized: false,
    tab: "leads",
    programs: [],
    campaigns: [],
    programId: localStorage.getItem("growth.programId") || "",
    leads: [],
    total: 0,
    filters: {},
    clients: null,
  };

  // --- helpers -------------------------------------------------------------
  const esc = (value) => escapeHtml(value == null ? "" : String(value));
  const money = new Intl.NumberFormat("he-IL", {
    style: "currency",
    currency: "ILS",
    maximumFractionDigits: 0,
  });
  const fmtMoney = (value) => (value == null || value === "" ? "—" : money.format(Number(value)));
  const fmtDate = (iso) => (iso ? new Date(iso).toLocaleDateString("he-IL") : "—");
  const fmtDateTime = (iso) =>
    iso
      ? new Date(iso).toLocaleString("he-IL", {
          day: "2-digit",
          month: "2-digit",
          year: "2-digit",
          hour: "2-digit",
          minute: "2-digit",
        })
      : "—";
  const options = (labels, selected, emptyLabel) =>
    (emptyLabel != null ? `<option value="">${esc(emptyLabel)}</option>` : "") +
    Object.entries(labels)
      .map(
        ([value, label]) =>
          `<option value="${esc(value)}"${value === selected ? " selected" : ""}>${esc(label)}</option>`,
      )
      .join("");
  // <input type="datetime-local"> value (local time) <-> ISO with offset.
  const localToIso = (value) => (value ? new Date(value).toISOString() : null);
  const isoToLocal = (iso) => {
    if (!iso) return "";
    const d = new Date(iso);
    const pad = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
  };
  const dayStartIso = (dateValue, plusDays = 0) => {
    if (!dateValue) return null;
    const d = new Date(`${dateValue}T00:00`);
    d.setDate(d.getDate() + plusDays);
    return d.toISOString();
  };
  const nullIfBlank = (value) => {
    const trimmed = (value || "").trim();
    return trimmed === "" ? null : trimmed;
  };

  function toast(message, isError) {
    const el = document.getElementById("growth-toast");
    if (!el) return;
    el.textContent = message;
    el.classList.toggle("growth-toast--error", Boolean(isError));
    el.hidden = false;
    clearTimeout(toast._timer);
    toast._timer = setTimeout(() => {
      el.hidden = true;
    }, 3500);
  }

  async function call(path, options) {
    try {
      return await apiFetch(`${API}${path}`, options);
    } catch (error) {
      toast(error.message || "הפעולה נכשלה", true);
      throw error;
    }
  }

  const post = (path, body) => call(path, { method: "POST", body: JSON.stringify(body || {}) });
  const patch = (path, body) => call(path, { method: "PATCH", body: JSON.stringify(body) });
  const put = (path, body) => call(path, { method: "PUT", body: JSON.stringify(body) });
  const del = (path) => call(path, { method: "DELETE" });

  // --- modal ---------------------------------------------------------------
  function openModal(html, wide) {
    const modal = document.getElementById("growth-modal");
    const card = modal.querySelector(".modal-card");
    card.className = `modal-card ${wide ? "modal-card--full" : "modal-card--wide"} growth-modal-card`;
    card.innerHTML = html;
    modal.hidden = false;
    card.querySelectorAll("[data-close]").forEach((btn) => btn.addEventListener("click", closeModal));
    return card;
  }

  function closeModal() {
    document.getElementById("growth-modal").hidden = true;
  }

  // --- shell ---------------------------------------------------------------
  function render() {
    const root = document.getElementById("growth-view");
    root.innerHTML = `
      <section class="growth-header">
        <div class="growth-title">
          <h1>צמיחה</h1>
          <div class="growth-program-picker">
            <select id="growth-program-select" aria-label="תוכנית צמיחה"></select>
            <button type="button" class="btn btn--ghost btn--small" id="growth-program-edit">עריכה</button>
            <button type="button" class="btn btn--ghost btn--small" id="growth-program-new">+ תוכנית</button>
          </div>
        </div>
        <p class="growth-program-meta" id="growth-program-meta"></p>
        <nav class="growth-tabs" role="tablist">
          <button type="button" data-tab="leads">לידים</button>
          <button type="button" data-tab="funnel">משפך</button>
          <button type="button" data-tab="campaigns">קמפיינים</button>
          ${extraTabs.map((t) => `<button type="button" data-tab="${esc(t.id)}">${esc(t.label)}</button>`).join("")}
        </nav>
      </section>
      <section class="growth-panel" id="growth-tab-body"></section>
      <div id="growth-toast" class="growth-toast" hidden></div>
    `;
    root.querySelectorAll("[data-tab]").forEach((btn) =>
      btn.addEventListener("click", () => switchTab(btn.dataset.tab)),
    );
    root.querySelector("#growth-program-select").addEventListener("change", (e) => {
      state.programId = e.target.value;
      localStorage.setItem("growth.programId", state.programId);
      renderProgramMeta();
      loadCampaigns().then(() => switchTab(state.tab));
    });
    root.querySelector("#growth-program-new").addEventListener("click", () => openProgramModal(null));
    root.querySelector("#growth-program-edit").addEventListener("click", () => {
      const program = currentProgram();
      if (program) openProgramModal(program);
      else toast("בחר תוכנית לעריכה");
    });
  }

  function currentProgram() {
    return state.programs.find((p) => p.id === state.programId) || null;
  }

  function renderProgramSelect() {
    const select = document.getElementById("growth-program-select");
    select.innerHTML =
      `<option value="">כל הלידים (ללא סינון תוכנית)</option>` +
      state.programs
        .map(
          (p) =>
            `<option value="${esc(p.id)}"${p.id === state.programId ? " selected" : ""}>${esc(p.name)}</option>`,
        )
        .join("");
    renderProgramMeta();
  }

  function renderProgramMeta() {
    const meta = document.getElementById("growth-program-meta");
    const program = currentProgram();
    if (!program) {
      meta.textContent = state.programs.length
        ? ""
        : "עדיין אין תוכנית צמיחה. אפשר לקלוט לידים גם בלי תוכנית, ולשייך אותם אחר כך.";
      return;
    }
    const today = new Date();
    const start = new Date(`${program.start_date}T00:00`);
    const end = new Date(`${program.end_date}T00:00`);
    const dayMs = 86400000;
    const elapsed = Math.floor((Math.min(today, end) - start) / dayMs) + 1;
    const progress =
      today < start
        ? `מתחילה ב-${fmtDate(program.start_date)}`
        : `יום ${Math.min(elapsed, program.duration_days)} מתוך ${program.duration_days} · נותרו ${Math.max(program.duration_days - elapsed, 0)} ימים`;
    meta.textContent = `${PROGRAM_STATUS_LABELS[program.status] || ""} · ${fmtDate(program.start_date)} עד ${fmtDate(program.end_date)} · ${progress}`;
  }

  function switchTab(tab) {
    state.tab = tab;
    document.querySelectorAll("#growth-view [data-tab]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.tab === tab);
    });
    const extra = extraTabs.find((t) => t.id === tab);
    if (extra) extra.render(document.getElementById("growth-tab-body"));
    else if (tab === "leads") renderLeadsTab();
    else if (tab === "funnel") renderFunnelTab();
    else renderCampaignsTab();
  }

  async function loadPrograms() {
    state.programs = await call("/programs");
    if (state.programId && !state.programs.some((p) => p.id === state.programId)) {
      state.programId = "";
    }
    renderProgramSelect();
  }

  async function loadCampaigns() {
    const query = state.programId ? `?program_id=${encodeURIComponent(state.programId)}` : "";
    state.campaigns = await call(`/campaigns${query}`);
  }

  async function loadClients() {
    if (state.clients) return state.clients;
    state.clients = await apiFetch("/clients");
    return state.clients;
  }

  // --- leads tab -----------------------------------------------------------
  function renderLeadsTab() {
    const body = document.getElementById("growth-tab-body");
    const f = state.filters;
    body.innerHTML = `
      <div class="growth-toolbar">
        <input type="search" id="gf-q" placeholder="חיפוש: שם, עסק, טלפון, אימייל" value="${esc(f.q || "")}" />
        <select id="gf-status">${options(STATUS_LABELS, f.status || "", "כל הסטטוסים")}</select>
        <select id="gf-quality">${options(QUALITY_LABELS, f.quality || "", "כל רמות האיכות")}</select>
        <select id="gf-source">${options(SOURCE_LABELS, f.source || "", "כל המקורות")}</select>
        <select id="gf-campaign">${campaignOptions(f.campaign_id || "", "כל הקמפיינים")}</select>
        <label class="growth-inline-label">מתאריך <input type="date" id="gf-from" value="${esc(f.from || "")}" /></label>
        <label class="growth-inline-label">עד <input type="date" id="gf-to" value="${esc(f.to || "")}" /></label>
        <label class="growth-check"><input type="checkbox" id="gf-due"${f.due ? " checked" : ""} /> מעקב שהגיע</label>
        <label class="growth-check"><input type="checkbox" id="gf-archived"${f.archived ? " checked" : ""} /> כולל ארכיון</label>
        <button type="button" class="btn btn--primary" id="growth-new-lead">+ ליד חדש</button>
      </div>
      <div id="growth-leads-count" class="growth-muted"></div>
      <div id="growth-leads-list" class="growth-leads"></div>
      <div class="growth-more"><button type="button" class="btn btn--ghost" id="growth-more" hidden>טען עוד</button></div>
    `;
    let debounce;
    const refilter = () => {
      clearTimeout(debounce);
      debounce = setTimeout(() => {
        readFilters();
        loadLeads(false);
      }, 250);
    };
    body.querySelectorAll(".growth-toolbar input, .growth-toolbar select").forEach((el) =>
      el.addEventListener(el.type === "search" ? "input" : "change", refilter),
    );
    body.querySelector("#growth-new-lead").addEventListener("click", () => openLeadForm(null));
    body.querySelector("#growth-more").addEventListener("click", () => loadLeads(true));
    loadLeads(false);
  }

  function readFilters() {
    const v = (id) => document.getElementById(id);
    state.filters = {
      q: v("gf-q").value.trim(),
      status: v("gf-status").value,
      quality: v("gf-quality").value,
      source: v("gf-source").value,
      campaign_id: v("gf-campaign").value,
      from: v("gf-from").value,
      to: v("gf-to").value,
      due: v("gf-due").checked,
      archived: v("gf-archived").checked,
    };
  }

  function leadsQuery(offset) {
    const f = state.filters;
    const params = new URLSearchParams({ limit: String(PAGE_SIZE), offset: String(offset) });
    if (f.q) params.set("q", f.q);
    if (f.status) params.append("status", f.status);
    if (f.quality) params.set("quality", f.quality);
    if (f.source) params.set("source", f.source);
    if (f.campaign_id) params.set("campaign_id", f.campaign_id);
    if (state.programId) params.set("program_id", state.programId);
    if (f.from) params.set("received_from", dayStartIso(f.from));
    if (f.to) params.set("received_to", dayStartIso(f.to, 1));
    if (f.due) params.set("follow_up_due", "true");
    if (f.archived) params.set("include_archived", "true");
    return params.toString();
  }

  async function loadLeads(append) {
    const offset = append ? state.leads.length : 0;
    const page = await call(`/leads?${leadsQuery(offset)}`);
    state.leads = append ? state.leads.concat(page.items) : page.items;
    state.total = page.total;
    renderLeadsList();
  }

  function campaignName(id) {
    const campaign = state.campaigns.find((c) => c.id === id);
    return campaign ? campaign.name : "";
  }

  function campaignOptions(selected, emptyLabel) {
    return (
      `<option value="">${esc(emptyLabel)}</option>` +
      state.campaigns
        .map(
          (c) =>
            `<option value="${esc(c.id)}"${c.id === selected ? " selected" : ""}>${esc(c.name)}</option>`,
        )
        .join("")
    );
  }

  function renderLeadsList() {
    const list = document.getElementById("growth-leads-list");
    if (!list) return;
    document.getElementById("growth-leads-count").textContent = state.total
      ? `${state.total} לידים`
      : "";
    document.getElementById("growth-more").hidden = state.leads.length >= state.total;
    if (!state.leads.length) {
      list.innerHTML = `<div class="empty-state">אין לידים להצגה. אפשר להוסיף ליד חדש בכפתור למעלה.</div>`;
      return;
    }
    const now = Date.now();
    list.innerHTML = state.leads
      .map((lead) => {
        const due = lead.next_follow_up_at && new Date(lead.next_follow_up_at).getTime() <= now;
        return `
        <button type="button" class="growth-lead-row${lead.archived ? " growth-lead-row--archived" : ""}" data-lead="${esc(lead.id)}">
          <span class="growth-lead-main">
            <strong>${esc(lead.name)}</strong>
            ${lead.business_name ? `<span class="growth-muted">${esc(lead.business_name)}</span>` : ""}
            ${lead.duplicate_of_id ? `<span class="growth-chip growth-chip--warn">כפול</span>` : ""}
          </span>
          <span class="growth-chip growth-status--${esc(lead.status)}">${esc(STATUS_LABELS[lead.status])}</span>
          <span class="growth-lead-meta">${esc(SOURCE_LABELS[lead.source])}${lead.campaign_id ? ` · ${esc(campaignName(lead.campaign_id))}` : ""}</span>
          <span class="growth-lead-meta">איכות: ${esc(QUALITY_LABELS[lead.quality])}</span>
          <span class="growth-lead-meta">נקלט ${esc(fmtDate(lead.received_at))}</span>
          <span class="growth-lead-meta${due ? " growth-due" : ""}">מעקב: ${esc(fmtDateTime(lead.next_follow_up_at))}</span>
          <span class="growth-lead-meta">${esc(fmtMoney(lead.potential_value_net))}</span>
        </button>`;
      })
      .join("");
    list.querySelectorAll("[data-lead]").forEach((row) =>
      row.addEventListener("click", () => openLeadDetail(row.dataset.lead)),
    );
  }

  // --- lead form (create / edit) -------------------------------------------
  function openLeadForm(lead) {
    const l = lead || {};
    const isNew = !lead;
    const card = openModal(`
      <h3>${isNew ? "ליד חדש" : "עריכת ליד"}</h3>
      <form id="growth-lead-form" class="growth-form">
        <label class="modal-field-label">שם *<input name="name" required maxlength="255" value="${esc(l.name)}" /></label>
        <label class="modal-field-label">עסק<input name="business_name" maxlength="255" value="${esc(l.business_name)}" /></label>
        <div class="growth-form-row">
          <label class="modal-field-label">טלפון<input name="phone" type="tel" maxlength="50" value="${esc(l.phone)}" /></label>
          <label class="modal-field-label">אימייל<input name="email" type="email" maxlength="320" value="${esc(l.email)}" /></label>
        </div>
        <div class="growth-form-row">
          <label class="modal-field-label">מקור *<select name="source" required>${options(SOURCE_LABELS, l.source || "paid")}</select></label>
          <label class="modal-field-label">ערוץ<input name="channel" maxlength="50" placeholder="למשל: אינסטגרם" value="${esc(l.channel)}" /></label>
        </div>
        <div class="growth-form-row">
          <label class="modal-field-label">קמפיין<select name="campaign_id">${campaignOptions(l.campaign_id || "", "ללא")}</select></label>
          <label class="modal-field-label">מודעה<input name="ad_name" maxlength="255" value="${esc(l.ad_name)}" /></label>
        </div>
        <div class="growth-form-row">
          <label class="modal-field-label">שירות מבוקש<input name="service_interest" maxlength="255" list="growth-services" value="${esc(l.service_interest)}" /></label>
          <label class="modal-field-label">שווי פוטנציאלי (לפני מע״מ)<input name="potential_value_net" type="number" min="0" step="0.01" value="${esc(l.potential_value_net)}" /></label>
        </div>
        <datalist id="growth-services">
          <option value="Business Focus"></option><option value="Menu Profit"></option>
          <option value="Profit Focus"></option><option value="Cash Flow Control"></option>
          <option value="Launch 360"></option>
        </datalist>
        <div class="growth-form-row">
          <label class="modal-field-label">איכות<select name="quality">${options(QUALITY_LABELS, l.quality || "unknown")}</select></label>
          <label class="modal-field-label">תאריך קליטה<input name="received_at" type="datetime-local" value="${esc(isoToLocal(l.received_at))}" /></label>
        </div>
        <label class="modal-field-label">מעקב הבא<input name="next_follow_up_at" type="datetime-local" value="${esc(isoToLocal(l.next_follow_up_at))}" /></label>
        <label class="modal-field-label">הערות<textarea name="notes" rows="3" maxlength="10000">${esc(l.notes)}</textarea></label>
        <div class="modal-actions">
          <button type="button" class="btn btn--ghost" data-close>ביטול</button>
          <button type="submit" class="btn btn--primary">${isNew ? "שמירה" : "עדכון"}</button>
        </div>
      </form>
    `);
    card.querySelector("#growth-lead-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const form = new FormData(event.target);
      const payload = {
        name: form.get("name").trim(),
        business_name: nullIfBlank(form.get("business_name")),
        phone: nullIfBlank(form.get("phone")),
        email: nullIfBlank(form.get("email")),
        source: form.get("source"),
        channel: nullIfBlank(form.get("channel")),
        campaign_id: form.get("campaign_id") || null,
        ad_name: nullIfBlank(form.get("ad_name")),
        service_interest: nullIfBlank(form.get("service_interest")),
        potential_value_net: nullIfBlank(form.get("potential_value_net")),
        quality: form.get("quality"),
        next_follow_up_at: localToIso(form.get("next_follow_up_at")),
        notes: nullIfBlank(form.get("notes")),
      };
      const receivedAt = localToIso(form.get("received_at"));
      if (receivedAt) payload.received_at = receivedAt;
      if (isNew) {
        if (state.programId) payload.program_id = state.programId;
        const created = await post("/leads", payload);
        closeModal();
        toast("הליד נשמר");
        await loadLeads(false);
        openLeadDetail(created.lead.id);
      } else {
        await patch(`/leads/${lead.id}`, payload);
        toast("הליד עודכן");
        await loadLeads(false);
        openLeadDetail(lead.id);
      }
    });
  }

  // --- lead detail ---------------------------------------------------------
  async function openLeadDetail(leadId) {
    const detail = await call(`/leads/${leadId}`);
    const lead = detail.lead;
    const clients = await loadClients().catch(() => []);
    const linkedClient = clients.find((c) => c.id === lead.client_id);
    const duplicates = detail.duplicates;
    const hasDuplicates = duplicates.leads.length || duplicates.clients.length;

    const card = openModal(
      `
      <div class="growth-detail-head">
        <div>
          <h3>${esc(lead.name)}${lead.business_name ? ` · ${esc(lead.business_name)}` : ""}</h3>
          <span class="growth-chip growth-status--${esc(lead.status)}">${esc(STATUS_LABELS[lead.status])}</span>
          <span class="growth-chip">איכות: ${esc(QUALITY_LABELS[lead.quality])}</span>
          ${lead.archived ? `<span class="growth-chip growth-chip--warn">בארכיון</span>` : ""}
        </div>
        <div class="growth-detail-actions">
          <button type="button" class="btn btn--ghost btn--small" id="gd-edit">עריכה</button>
          <button type="button" class="btn btn--ghost btn--small" id="gd-archive">${lead.archived ? "החזרה מהארכיון" : "העברה לארכיון"}</button>
          <button type="button" class="btn btn--ghost btn--small" data-close>סגירה</button>
        </div>
      </div>

      ${
        hasDuplicates
          ? `<div class="growth-alert">
              <strong>חשד לכפילות.</strong> לא בוצע מיזוג, ההחלטה שלך.
              ${duplicates.leads
                .map(
                  (d) => `<div class="growth-alert-row">ליד: ${esc(d.name)} (${esc(fmtDate(d.received_at))}, ${esc(STATUS_LABELS[d.status])})
                    <button type="button" class="btn btn--ghost btn--small" data-dup-of="${esc(d.id)}">סמן ליד זה ככפול שלו</button>
                    <button type="button" class="btn btn--ghost btn--small" data-open-lead="${esc(d.id)}">פתח</button></div>`,
                )
                .join("")}
              ${duplicates.clients
                .map(
                  (c) => `<div class="growth-alert-row">לקוח קיים: ${esc(c.name)} (לפי ${c.matched_on === "phone" ? "טלפון" : "אימייל"})
                    <button type="button" class="btn btn--ghost btn--small" data-link-client="${esc(c.client_id)}">קשר ללקוח הזה</button></div>`,
                )
                .join("")}
            </div>`
          : ""
      }
      ${lead.duplicate_of_id ? `<div class="growth-alert">הליד מסומן ככפול. <button type="button" class="btn btn--ghost btn--small" id="gd-undup">ביטול הסימון</button></div>` : ""}

      <div class="growth-detail-grid">
        <div class="growth-detail-col">
          <h4>פרטים</h4>
          <dl class="growth-dl">
            <dt>טלפון</dt><dd>${lead.phone ? `<a dir="ltr" href="tel:${esc(lead.phone_normalized || lead.phone)}">${esc(lead.phone)}</a>` : "—"}</dd>
            <dt>אימייל</dt><dd>${lead.email ? `<a href="mailto:${esc(lead.email)}">${esc(lead.email)}</a>` : "—"}</dd>
            <dt>מקור</dt><dd>${esc(SOURCE_LABELS[lead.source])}${lead.channel ? ` · ${esc(lead.channel)}` : ""}</dd>
            <dt>קמפיין</dt><dd>${esc(campaignName(lead.campaign_id) || "—")}${lead.ad_name ? ` · ${esc(lead.ad_name)}` : ""}</dd>
            <dt>שירות</dt><dd>${esc(lead.service_interest || "—")}</dd>
            <dt>שווי פוטנציאלי</dt><dd>${esc(fmtMoney(lead.potential_value_net))}</dd>
            <dt>נקלט</dt><dd>${esc(fmtDateTime(lead.received_at))}</dd>
            <dt>קשר אחרון</dt><dd>${esc(fmtDateTime(lead.last_contact_at))}</dd>
            <dt>מעקב הבא</dt><dd>${esc(fmtDateTime(lead.next_follow_up_at))}</dd>
            ${lead.lost_reason ? `<dt>סיבת אובדן</dt><dd>${esc(lead.lost_reason)}</dd>` : ""}
            ${lead.disqualify_reason ? `<dt>סיבת פסילה</dt><dd>${esc(lead.disqualify_reason)}</dd>` : ""}
            ${lead.notes ? `<dt>הערות</dt><dd class="growth-pre">${esc(lead.notes)}</dd>` : ""}
          </dl>

          <h4>שינוי סטטוס</h4>
          <div class="growth-form">
            <select id="gd-status">${options(STATUS_LABELS, lead.status)}</select>
            <input id="gd-reason" placeholder="סיבה (חובה ל״אבד״ ול״לא רלוונטי״)" maxlength="2000" />
            <input id="gd-status-note" placeholder="הערה לשינוי (לא חובה)" maxlength="2000" />
            <button type="button" class="btn btn--primary btn--small" id="gd-status-save">עדכון סטטוס</button>
          </div>

          <h4>לקוח</h4>
          <div class="growth-form">
            ${linkedClient ? `<p>מקושר ללקוח: <strong>${esc(linkedClient.name)}</strong></p>` : `<p class="growth-muted">לא מקושר ללקוח.</p>`}
            <select id="gd-client"><option value="">${linkedClient ? "ביטול הקישור" : "בחר לקוח קיים..."}</option>${clients
              .map((c) => `<option value="${esc(c.id)}"${c.id === lead.client_id ? " selected" : ""}>${esc(c.name)}</option>`)
              .join("")}</select>
            <button type="button" class="btn btn--ghost btn--small" id="gd-link">שמירת קישור</button>
            <label class="growth-check"><input type="checkbox" id="gd-create-project" /> ליצור גם פרויקט ללקוח</label>
            <button type="button" class="btn btn--primary btn--small" id="gd-convert">${linkedClient ? "המרה ללקוח המקושר" : "המרה ללקוח"}</button>
            <p class="growth-muted growth-small">המרה בלי לקוח מקושר או נבחר יוצרת לקוח חדש מפרטי הליד. פרויקט נוצר רק אם סימנת.</p>
          </div>

          <div id="gd-extra"></div>

          <h4>מעקב בטרלו</h4>
          <div class="growth-form">
            ${
              lead.trello_card_id
                ? `<a class="btn btn--ghost btn--small" target="_blank" rel="noopener" href="https://trello.com/c/${esc(lead.trello_card_id)}">פתיחת כרטיס המעקב</a>`
                : `<button type="button" class="btn btn--ghost btn--small" id="gd-trello">יצירת כרטיס מעקב בטרלו</button>
                   <p class="growth-muted growth-small">הכרטיס נפתח ברשימה "צמיחה - מעקב". לא נשלחים לטרלו טלפון או אימייל.</p>`
            }
          </div>
        </div>

        <div class="growth-detail-col">
          <h4>יומן אינטראקציות</h4>
          <form class="growth-form" id="gd-activity-form">
            <div class="growth-form-row">
              <select name="kind">${options(ACTIVITY_LABELS, "call")}</select>
              <input name="occurred_at" type="datetime-local" aria-label="מתי" />
            </div>
            <textarea name="summary" rows="2" required maxlength="10000" placeholder="מה היה?"></textarea>
            <label class="modal-field-label">מעקב הבא (לא חובה)<input name="next_follow_up_at" type="datetime-local" /></label>
            <button type="submit" class="btn btn--primary btn--small">הוספה ליומן</button>
          </form>
          <ul class="growth-timeline">
            ${
              detail.activities.length
                ? detail.activities
                    .map(
                      (a) => `<li><span class="growth-chip">${esc(ACTIVITY_LABELS[a.kind])}</span>
                        <span class="growth-muted">${esc(fmtDateTime(a.occurred_at))}</span>
                        <div class="growth-pre">${esc(a.summary)}</div></li>`,
                    )
                    .join("")
                : `<li class="growth-muted">עדיין אין אינטראקציות.</li>`
            }
          </ul>

          <h4>היסטוריית סטטוסים</h4>
          <ul class="growth-timeline">
            ${detail.status_changes
              .map(
                (c) => `<li>${c.from_status ? `${esc(STATUS_LABELS[c.from_status])} ← ` : ""}<strong>${esc(STATUS_LABELS[c.to_status])}</strong>
                  <span class="growth-muted">${esc(fmtDateTime(c.changed_at))}</span>
                  ${c.note ? `<div class="growth-muted">${esc(c.note)}</div>` : ""}</li>`,
              )
              .join("")}
          </ul>
        </div>
      </div>
    `,
      true,
    );

    const refresh = async (message) => {
      if (message) toast(message);
      await loadLeads(false);
      await openLeadDetail(lead.id);
    };

    card.querySelector("#gd-edit").addEventListener("click", () => openLeadForm(lead));
    card.querySelector("#gd-archive").addEventListener("click", async () => {
      await post(`/leads/${lead.id}/archive`, { archived: !lead.archived });
      await refresh(lead.archived ? "הליד הוחזר" : "הליד הועבר לארכיון");
    });
    card.querySelector("#gd-status-save").addEventListener("click", async () => {
      await post(`/leads/${lead.id}/status`, {
        status: card.querySelector("#gd-status").value,
        reason: nullIfBlank(card.querySelector("#gd-reason").value),
        note: nullIfBlank(card.querySelector("#gd-status-note").value),
      });
      await refresh("הסטטוס עודכן");
    });
    card.querySelector("#gd-link").addEventListener("click", async () => {
      await post(`/leads/${lead.id}/link-client`, {
        client_id: card.querySelector("#gd-client").value || null,
      });
      await refresh("הקישור נשמר");
    });
    card.querySelector("#gd-convert").addEventListener("click", async () => {
      const result = await post(`/leads/${lead.id}/convert`, {
        client_id: card.querySelector("#gd-client").value || null,
        create_project: card.querySelector("#gd-create-project").checked,
      });
      state.clients = null;
      await refresh(
        result.client_created
          ? `נוצר לקוח חדש: ${result.client_name}`
          : `הליד קושר ללקוח ${result.client_name}`,
      );
    });
    const trelloBtn = card.querySelector("#gd-trello");
    if (trelloBtn) {
      trelloBtn.addEventListener("click", async () => {
        trelloBtn.disabled = true;
        try {
          await post(`/leads/${lead.id}/trello-card`);
          await refresh("נוצר כרטיס מעקב בטרלו");
        } finally {
          trelloBtn.disabled = false;
        }
      });
    }
    card.querySelector("#gd-activity-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const form = new FormData(event.target);
      const payload = { kind: form.get("kind"), summary: form.get("summary").trim() };
      const occurred = localToIso(form.get("occurred_at"));
      if (occurred) payload.occurred_at = occurred;
      const followUp = localToIso(form.get("next_follow_up_at"));
      if (followUp) payload.next_follow_up_at = followUp;
      await post(`/leads/${lead.id}/activities`, payload);
      await refresh("נוסף ליומן");
    });
    card.querySelectorAll("[data-dup-of]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        await post(`/leads/${lead.id}/mark-duplicate`, { duplicate_of_id: btn.dataset.dupOf });
        await refresh("סומן ככפול");
      }),
    );
    const undup = card.querySelector("#gd-undup");
    if (undup) {
      undup.addEventListener("click", async () => {
        await post(`/leads/${lead.id}/mark-duplicate`, { duplicate_of_id: null });
        await refresh("הסימון בוטל");
      });
    }
    card.querySelectorAll("[data-open-lead]").forEach((btn) =>
      btn.addEventListener("click", () => openLeadDetail(btn.dataset.openLead)),
    );
    card.querySelectorAll("[data-link-client]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        await post(`/leads/${lead.id}/link-client`, { client_id: btn.dataset.linkClient });
        await refresh("הליד קושר ללקוח");
      }),
    );
    const extra = card.querySelector("#gd-extra");
    leadDetailHooks.forEach((hook) => hook(extra, lead, () => refresh()));
  }

  // --- funnel tab ----------------------------------------------------------
  async function renderFunnelTab() {
    const body = document.getElementById("growth-tab-body");
    body.innerHTML = `<div class="growth-muted">טוען...</div>`;
    const query = state.programId ? `?program_id=${encodeURIComponent(state.programId)}` : "";
    const funnel = await call(`/funnel${query}`);
    if (!funnel.total) {
      body.innerHTML = `<div class="empty-state">עדיין אין לידים, אז אין משפך להציג.</div>`;
      return;
    }
    const top = funnel.stages[0].reached || 1;
    body.innerHTML = `
      <p class="growth-muted">לידים ייחודיים: ${funnel.total} (לידים שסומנו ככפולים לא נספרים). "הגיעו" = לידים שעברו בשלב הזה או התקדמו ממנו.</p>
      <div class="growth-funnel">
        ${funnel.stages
          .map((s) => {
            const pct = Math.round((s.reached / top) * 100);
            return `<div class="growth-funnel-row">
              <span class="growth-funnel-label">${esc(STATUS_LABELS[s.status])}</span>
              <span class="growth-funnel-bar"><span style="width:${pct}%"></span></span>
              <span class="growth-funnel-num">${s.reached} הגיעו · ${pct}%</span>
              <span class="growth-funnel-num growth-muted">${s.current} כרגע</span>
            </div>`;
          })
          .join("")}
      </div>
      <p class="growth-muted">יצאו מהמשפך: ${funnel.lost} אבדו · ${funnel.not_relevant} לא רלוונטיים</p>
    `;
  }

  // --- campaigns tab -------------------------------------------------------
  async function renderCampaignsTab() {
    const body = document.getElementById("growth-tab-body");
    const query = new URLSearchParams({ include_archived: "true" });
    if (state.programId) query.set("program_id", state.programId);
    const campaigns = await call(`/campaigns?${query}`);
    body.innerHTML = `
      <div class="growth-toolbar">
        <span class="growth-muted">רשימת הקמפיינים לשיוך לידים. ניהול תקציב והוצאות ייכנס בשלב 3.</span>
        <button type="button" class="btn btn--primary" id="growth-new-campaign">+ קמפיין</button>
      </div>
      <div class="growth-leads">
        ${
          campaigns.length
            ? campaigns
                .map(
                  (c) => `<div class="growth-lead-row growth-campaign-row${c.archived ? " growth-lead-row--archived" : ""}">
                    <span class="growth-lead-main"><strong>${esc(c.name)}</strong>
                      <span class="growth-muted">${esc(CHANNEL_LABELS[c.channel])}</span></span>
                    <span class="growth-chip">${c.is_paid ? "ממומן" : "לא ממומן"}</span>
                    <span class="growth-lead-meta">${esc(CAMPAIGN_STATUS_LABELS[c.status])}</span>
                    <span class="growth-lead-meta">${esc(fmtDate(c.start_date))} עד ${esc(fmtDate(c.end_date))}</span>
                    <span class="growth-lead-meta">תקציב מתוכנן: ${esc(fmtMoney(c.planned_budget_net))}</span>
                    <span><button type="button" class="btn btn--ghost btn--small" data-edit-campaign="${esc(c.id)}">עריכה</button>
                    <button type="button" class="btn btn--ghost btn--small" data-archive-campaign="${esc(c.id)}" data-archived="${c.archived}">${c.archived ? "החזרה" : "ארכיון"}</button></span>
                  </div>`,
                )
                .join("")
            : `<div class="empty-state">עדיין אין קמפיינים.</div>`
        }
      </div>
    `;
    body.querySelector("#growth-new-campaign").addEventListener("click", () => openCampaignForm(null));
    body.querySelectorAll("[data-edit-campaign]").forEach((btn) =>
      btn.addEventListener("click", () =>
        openCampaignForm(campaigns.find((c) => c.id === btn.dataset.editCampaign)),
      ),
    );
    body.querySelectorAll("[data-archive-campaign]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        await patch(`/campaigns/${btn.dataset.archiveCampaign}`, {
          archived: btn.dataset.archived !== "true",
        });
        await loadCampaigns();
        renderCampaignsTab();
      }),
    );
  }

  function openCampaignForm(campaign) {
    const c = campaign || {};
    const card = openModal(`
      <h3>${campaign ? "עריכת קמפיין" : "קמפיין חדש"}</h3>
      <form id="growth-campaign-form" class="growth-form">
        <label class="modal-field-label">שם *<input name="name" required maxlength="255" value="${esc(c.name)}" /></label>
        <div class="growth-form-row">
          <label class="modal-field-label">ערוץ<select name="channel">${options(CHANNEL_LABELS, c.channel || "meta")}</select></label>
          <label class="modal-field-label">סטטוס<select name="status">${options(CAMPAIGN_STATUS_LABELS, c.status || "planned")}</select></label>
        </div>
        <label class="growth-check"><input type="checkbox" name="is_paid"${c.is_paid || !campaign ? " checked" : ""} /> קמפיין ממומן (נכנס לחישובי CPL)</label>
        <div class="growth-form-row">
          <label class="modal-field-label">מתאריך<input name="start_date" type="date" value="${esc(c.start_date)}" /></label>
          <label class="modal-field-label">עד תאריך<input name="end_date" type="date" value="${esc(c.end_date)}" /></label>
        </div>
        <label class="modal-field-label">תקציב מתוכנן (לפני מע״מ)<input name="planned_budget_net" type="number" min="0" step="0.01" value="${esc(c.planned_budget_net)}" /></label>
        <div class="modal-actions">
          <button type="button" class="btn btn--ghost" data-close>ביטול</button>
          <button type="submit" class="btn btn--primary">שמירה</button>
        </div>
      </form>
    `);
    card.querySelector("#growth-campaign-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const form = new FormData(event.target);
      const payload = {
        name: form.get("name").trim(),
        channel: form.get("channel"),
        status: form.get("status"),
        is_paid: form.get("is_paid") === "on",
        start_date: form.get("start_date") || null,
        end_date: form.get("end_date") || null,
        planned_budget_net: nullIfBlank(form.get("planned_budget_net")),
      };
      if (campaign) {
        await patch(`/campaigns/${campaign.id}`, payload);
      } else {
        if (state.programId) payload.program_id = state.programId;
        await post("/campaigns", payload);
      }
      closeModal();
      toast("הקמפיין נשמר");
      await loadCampaigns();
      if (state.tab === "campaigns") renderCampaignsTab();
    });
  }

  // --- program form --------------------------------------------------------
  function openProgramModal(program) {
    const p = program || {};
    const card = openModal(`
      <h3>${program ? "עריכת תוכנית" : "תוכנית צמיחה חדשה"}</h3>
      <form id="growth-program-form" class="growth-form">
        <label class="modal-field-label">שם *<input name="name" required maxlength="255" value="${esc(p.name || (program ? "" : "GROWTH 60"))}" /></label>
        <div class="growth-form-row">
          <label class="modal-field-label">תאריך התחלה *<input name="start_date" type="date" required value="${esc(p.start_date)}" /></label>
          <label class="modal-field-label">משך (ימים)<input name="duration_days" type="number" min="1" max="730" value="${esc(p.duration_days || 60)}" /></label>
        </div>
        <div class="growth-form-row">
          <label class="modal-field-label">סטטוס<select name="status">${options(PROGRAM_STATUS_LABELS, p.status || "draft")}</select></label>
          <label class="modal-field-label">שיעור מע״מ<input name="vat_rate" type="number" min="0" max="1" step="0.0001" value="${esc(p.vat_rate || "0.18")}" /></label>
        </div>
        <label class="modal-field-label">הערות<textarea name="notes" rows="2" maxlength="5000">${esc(p.notes)}</textarea></label>
        <p class="growth-muted growth-small">יעדים ותקציבים ייכנסו בשלב 3, עם היסטוריית שינויים.</p>
        <div class="modal-actions${program ? " modal-actions--split" : ""}">
          ${program ? `<button type="button" class="btn btn--danger" id="growth-program-delete">מחיקת תוכנית</button>` : ""}
          <div class="modal-actions">
            <button type="button" class="btn btn--ghost" data-close>ביטול</button>
            <button type="submit" class="btn btn--primary">שמירה</button>
          </div>
        </div>
      </form>
    `);
    // A program with no active expenses can be deleted (its leads and deals stay,
    // unassigned); otherwise the toast says why (close it instead).
    card.querySelector("#growth-program-delete")?.addEventListener("click", async () => {
      if (!confirm(`למחוק את התוכנית "${program.name}"? הקמפיינים, היעדים והבקרות שלה יימחקו. הלידים והעסקאות יישארו, בלי שיוך לתוכנית. הוצאות בארכיון יימחקו איתה. תוכנית עם הוצאות פעילות לא תימחק.`)) return;
      try {
        await del(`/programs/${program.id}`);
      } catch (_) {
        return;
      }
      if (state.programId === program.id) {
        state.programId = "";
        localStorage.removeItem("growth.programId");
      }
      closeModal();
      toast("התוכנית נמחקה");
      await loadPrograms();
      await loadCampaigns();
      switchTab(state.tab);
    });
    card.querySelector("#growth-program-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const form = new FormData(event.target);
      const payload = {
        name: form.get("name").trim(),
        start_date: form.get("start_date"),
        duration_days: Number(form.get("duration_days") || 60),
        status: form.get("status"),
        vat_rate: form.get("vat_rate") || "0.18",
        notes: nullIfBlank(form.get("notes")),
      };
      const saved = program
        ? await patch(`/programs/${program.id}`, payload)
        : await post("/programs", payload);
      state.programId = saved.id;
      localStorage.setItem("growth.programId", saved.id);
      closeModal();
      toast("התוכנית נשמרה");
      await loadPrograms();
      await loadCampaigns();
      switchTab(state.tab);
    });
  }

  // --- entry point ---------------------------------------------------------
  async function open() {
    if (!state.initialized) {
      render();
      state.initialized = true;
    }
    try {
      await loadPrograms();
      await loadCampaigns();
    } catch (_) {
      return; // toast already shown
    }
    switchTab(state.tab);
  }

  document.addEventListener("keydown", (event) => {
    const modal = document.getElementById("growth-modal");
    if (event.key === "Escape" && modal && !modal.hidden) closeModal();
  });
  document.addEventListener("click", (event) => {
    const modal = document.getElementById("growth-modal");
    if (modal && event.target === modal) closeModal();
  });

  window.GrowthModule = {
    open,
    registerTab: (id, label, renderFn) => extraTabs.push({ id, label, render: renderFn }),
    onLeadDetail: (hook) => leadDetailHooks.push(hook),
    kit: {
      state,
      call,
      post,
      patch,
      put,
      del,
      esc,
      fmtMoney,
      fmtDate,
      options,
      toast,
      openModal,
      closeModal,
      loadClients,
      nullIfBlank,
      campaignOptions,
      campaignName,
      currentProgram,
      openLeadDetail,
      SOURCE_LABELS,
    },
  };
})();
