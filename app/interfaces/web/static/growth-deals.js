// GROWTH module UI — stage 2: deals, service catalog and collection.
//
// Plugs into growth.js through `GrowthModule.registerTab` / `onLeadDetail`
// and reuses its helpers (`GrowthModule.kit`). Green Invoice stays read-only:
// documents are only *linked* to deals here, never created or changed.

(function () {
  "use strict";

  if (!window.GrowthModule) return;
  const G = window.GrowthModule;
  const k = G.kit;
  const { esc, fmtMoney, fmtDate, options, toast, post, patch, put, del, call } = k;

  const DEAL_STATUS_LABELS = { open: "פתוחה", won: "נסגרה", lost: "אבדה", cancelled: "בוטלה" };
  const BILLING_LABELS = { one_time: "חד פעמי", monthly: "חודשי", custom: "תמחור פרטני" };
  const KIND_LABELS = { receipt: "קבלה", credit: "זיכוי", invoice_ref: "חשבונית (לא גבייה)" };
  const DOC_TYPE_LABELS = { 305: "חשבונית מס", 320: "חשבונית מס/קבלה", 330: "זיכוי", 400: "קבלה" };
  const COST_LABELS = { hours: "שעות עבודה", expense: "הוצאה" };

  const state = { services: null, dealFilters: { status: "" } };

  const todayIso = () => new Date().toISOString().slice(0, 10);
  const daysAgoIso = (days) => {
    const d = new Date();
    d.setDate(d.getDate() - days);
    return d.toISOString().slice(0, 10);
  };

  async function loadServices(force) {
    if (!state.services || force) state.services = await call("/services?include_inactive=true");
    return state.services;
  }

  async function clientNames() {
    const clients = await k.loadClients().catch(() => []);
    return Object.fromEntries(clients.map((c) => [c.id, c.name]));
  }

  function totalsGrid(t) {
    const cell = (label, value, extra) =>
      `<div class="growth-kpi${extra ? ` ${extra}` : ""}"><span>${esc(label)}</span><strong>${esc(fmtMoney(value))}</strong></div>`;
    return `<div class="growth-kpis">
      ${cell("מחיר", t.price_net)}
      ${Number(t.credited_net) ? cell("זיכויים", t.credited_net) : ""}
      ${cell("שווי עסקה", t.value_net)}
      ${cell("נגבה", t.collected_net, "growth-kpi--good")}
      ${cell("יתרת גבייה", t.balance_net, Number(t.balance_net) > 0 ? "growth-kpi--warn" : "")}
      ${t.costs_net != null ? cell("עלויות ביצוע", t.costs_net) : ""}
      ${t.profit_net != null ? cell("רווח עסקה", t.profit_net) : ""}
    </div>
    <p class="growth-muted growth-small">כל הסכומים לפני מע״מ. חשבונית לא נספרת כגבייה, רק קבלה.</p>`;
  }

  function dealRow(item, names) {
    const d = item.deal;
    const t = item.totals;
    return `<button type="button" class="growth-lead-row growth-deal-row${d.archived_at ? " growth-lead-row--archived" : ""}" data-deal="${esc(d.id)}">
      <span class="growth-lead-main"><strong>${esc(d.title)}</strong>
        <span class="growth-muted">${esc(names[d.client_id] || "")}</span></span>
      <span class="growth-chip growth-deal--${esc(d.status)}">${esc(DEAL_STATUS_LABELS[d.status])}</span>
      <span class="growth-lead-meta">שווי: ${esc(fmtMoney(t.value_net))}</span>
      <span class="growth-lead-meta">נגבה: ${esc(fmtMoney(t.collected_net))}</span>
      <span class="growth-lead-meta${Number(t.balance_net) > 0 ? " growth-due" : ""}">יתרה: ${esc(fmtMoney(t.balance_net))}</span>
      <span class="growth-lead-meta">${d.closed_at ? `נסגרה ${esc(fmtDate(d.closed_at))}` : d.expected_close_date ? `צפי ${esc(fmtDate(d.expected_close_date))}` : ""}</span>
    </button>`;
  }

  // --- deals tab -----------------------------------------------------------
  async function renderDealsTab(body) {
    const f = state.dealFilters;
    body.innerHTML = `
      <div class="growth-toolbar">
        <input type="search" id="gdl-q" placeholder="חיפוש עסקה" value="${esc(f.q || "")}" />
        <select id="gdl-status">${options(DEAL_STATUS_LABELS, f.status || "", "כל הסטטוסים")}</select>
        <label class="growth-check"><input type="checkbox" id="gdl-archived"${f.archived ? " checked" : ""} /> כולל ארכיון</label>
        <button type="button" class="btn btn--ghost" id="gdl-services">קטלוג שירותים</button>
        <button type="button" class="btn btn--primary" id="gdl-new">+ עסקה</button>
      </div>
      <div id="gdl-count" class="growth-muted"></div>
      <div id="gdl-list" class="growth-leads"></div>`;
    let debounce;
    const reload = () => {
      clearTimeout(debounce);
      debounce = setTimeout(() => {
        f.q = body.querySelector("#gdl-q").value.trim();
        f.status = body.querySelector("#gdl-status").value;
        f.archived = body.querySelector("#gdl-archived").checked;
        loadDeals(body);
      }, 250);
    };
    body.querySelector("#gdl-q").addEventListener("input", reload);
    body.querySelector("#gdl-status").addEventListener("change", reload);
    body.querySelector("#gdl-archived").addEventListener("change", reload);
    body.querySelector("#gdl-new").addEventListener("click", () => openDealForm(null, {}));
    body.querySelector("#gdl-services").addEventListener("click", openServicesModal);
    await loadDeals(body);
  }

  async function loadDeals(body) {
    const f = state.dealFilters;
    const query = new URLSearchParams({ limit: "200" });
    if (f.q) query.set("q", f.q);
    if (f.status) query.append("status", f.status);
    if (f.archived) query.set("include_archived", "true");
    const program = k.currentProgram();
    if (program) query.set("program_id", program.id);
    const [page, names] = await Promise.all([call(`/deals?${query}`), clientNames()]);
    const list = body.querySelector("#gdl-list");
    if (!list) return;
    body.querySelector("#gdl-count").textContent = page.total ? `${page.total} עסקאות` : "";
    list.innerHTML = page.items.length
      ? page.items.map((item) => dealRow(item, names)).join("")
      : `<div class="empty-state">אין עסקאות להצגה. עסקה נפתחת מכרטיס ליד או בכפתור "+ עסקה".</div>`;
    list.querySelectorAll("[data-deal]").forEach((row) =>
      row.addEventListener("click", () => openDealDetail(row.dataset.deal)),
    );
  }

  // --- collection tab ------------------------------------------------------
  async function renderCollectionsTab(body) {
    const program = k.currentProgram();
    const query = program ? `?program_id=${encodeURIComponent(program.id)}` : "";
    const [balances, names] = await Promise.all([call(`/collections${query}`), clientNames()]);
    body.innerHTML = `
      <h3 class="growth-section-title">יתרות פתוחות (עסקאות שנסגרו)</h3>
      <div class="growth-kpis">
        <div class="growth-kpi"><span>שווי</span><strong>${esc(fmtMoney(balances.total_value_net))}</strong></div>
        <div class="growth-kpi growth-kpi--good"><span>נגבה</span><strong>${esc(fmtMoney(balances.total_collected_net))}</strong></div>
        <div class="growth-kpi growth-kpi--warn"><span>יתרה לגבייה</span><strong>${esc(fmtMoney(balances.total_balance_net))}</strong></div>
      </div>
      <div class="growth-leads" id="gcl-list">${
        balances.items.length
          ? balances.items.map((item) => dealRow(item, names)).join("")
          : `<div class="empty-state">אין יתרות פתוחות.</div>`
      }</div>

      <h3 class="growth-section-title">מסמכים מחשבונית ירוקה שעוד לא שויכו</h3>
      <div class="growth-toolbar">
        <label class="growth-inline-label">מתאריך <input type="date" id="gcl-from" value="${esc(daysAgoIso(60))}" /></label>
        <label class="growth-inline-label">עד <input type="date" id="gcl-to" value="${esc(todayIso())}" /></label>
        <button type="button" class="btn btn--ghost" id="gcl-load">טעינה</button>
      </div>
      <div id="gcl-candidates" class="growth-leads"></div>`;
    body.querySelectorAll("[data-deal]").forEach((row) =>
      row.addEventListener("click", () => openDealDetail(row.dataset.deal)),
    );
    const loadCandidates = () =>
      renderCandidates(
        body.querySelector("#gcl-candidates"),
        body.querySelector("#gcl-from").value,
        body.querySelector("#gcl-to").value,
        null,
        () => renderCollectionsTab(body),
      );
    body.querySelector("#gcl-load").addEventListener("click", loadCandidates);
    loadCandidates();
  }

  async function renderCandidates(container, from, to, deal, onLinked) {
    container.innerHTML = `<div class="growth-muted">טוען מסמכים...</div>`;
    const query = new URLSearchParams({ from, to });
    if (deal) query.set("client_id", deal.client_id);
    let candidates;
    try {
      candidates = await apiFetch(`/growth/payments/candidates?${query}`);
    } catch (error) {
      container.innerHTML = `<div class="empty-state">${esc(error.message || "לא ניתן לטעון מחשבונית ירוקה.")}</div>`;
      return;
    }
    if (!candidates.length) {
      container.innerHTML = `<div class="empty-state">אין מסמכים פתוחים לשיוך בטווח הזה.</div>`;
      return;
    }
    let dealOptions = "";
    if (!deal) {
      const [page, names] = await Promise.all([
        call("/deals?limit=200&status=won&status=open"),
        clientNames(),
      ]);
      dealOptions = page.items
        .map(
          (i) =>
            `<option value="${esc(i.deal.id)}">${esc(i.deal.title)} · ${esc(names[i.deal.client_id] || "")} · יתרה ${esc(fmtMoney(i.totals.balance_net))}</option>`,
        )
        .join("");
    }
    container.innerHTML = candidates
      .map((c) => {
        const suggested = !deal && c.suggested_deal_ids.length ? c.suggested_deal_ids[0] : "";
        return `<div class="growth-lead-row growth-candidate-row" data-ext="${esc(c.external_id)}" data-date="${esc(c.date.slice(0, 10))}">
          <span class="growth-lead-main"><strong>${esc(DOC_TYPE_LABELS[c.document_type] || "מסמך")} ${esc(c.document_number || "")}</strong>
            <span class="growth-muted">${esc(c.client_name || "")} · ${esc(fmtDate(c.date))}</span></span>
          <span class="growth-chip growth-kind--${esc(c.kind)}">${esc(KIND_LABELS[c.kind])}</span>
          <span class="growth-lead-meta">סכום כולל מע״מ: ${esc(fmtMoney(c.amount_gross))}</span>
          <span class="growth-lead-meta">נותר לשיוך: ${esc(fmtMoney(c.remaining_gross))}</span>
          <span class="growth-candidate-actions">
            ${deal ? "" : `<select data-deal-select aria-label="עסקה"><option value="">בחר עסקה...</option>${dealOptions}</select>`}
            <input type="number" min="0" step="0.01" data-amount value="${esc(c.remaining_gross)}" aria-label="סכום לשיוך כולל מע״מ" />
            <button type="button" class="btn btn--primary btn--small" data-link>שיוך</button>
          </span>
        </div>`;
      })
      .join("");
    container.querySelectorAll(".growth-candidate-row").forEach((row) => {
      const select = row.querySelector("[data-deal-select]");
      const candidate = candidates.find((c) => c.external_id === row.dataset.ext);
      if (select && candidate.suggested_deal_ids.length) select.value = candidate.suggested_deal_ids[0];
      row.querySelector("[data-link]").addEventListener("click", async () => {
        const dealId = deal ? deal.id : select.value;
        if (!dealId) {
          toast("בחר עסקה לשיוך", true);
          return;
        }
        await post("/payments/links", {
          deal_id: dealId,
          external_id: row.dataset.ext,
          document_date: row.dataset.date,
          amount_gross: k.nullIfBlank(row.querySelector("[data-amount]").value),
        });
        toast(candidate.kind === "invoice_ref" ? "החשבונית שויכה (לא נספרת כגבייה)" : "המסמך שויך");
        onLinked();
      });
    });
  }

  // --- deal form -----------------------------------------------------------
  async function openDealForm(deal, prefill) {
    const d = deal || {};
    const [clients, services] = await Promise.all([k.loadClients().catch(() => []), loadServices()]);
    const program = k.currentProgram();
    const clientId = d.client_id || prefill.client_id || "";
    const card = k.openModal(`
      <div class="growth-detail-head"><h3>${deal ? "עריכת עסקה" : "עסקה חדשה"}</h3>
        <button type="button" class="btn btn--ghost btn--small" data-close>סגירה</button></div>
      <form class="growth-form" id="growth-deal-form">
        ${prefill.lead_name ? `<p class="growth-muted">מליד: <strong>${esc(prefill.lead_name)}</strong> (המקור והקמפיין יועתקו מהליד)</p>` : ""}
        <label class="modal-field-label">לקוח *
          <select name="client_id" required><option value="">בחר לקוח...</option>${clients
            .map((c) => `<option value="${esc(c.id)}"${c.id === clientId ? " selected" : ""}>${esc(c.name)}</option>`)
            .join("")}</select></label>
        <label class="modal-field-label">שירות
          <select name="service_id"><option value="">ללא שירות מהקטלוג</option>${services
            .filter((s) => s.is_active || s.id === d.service_id)
            .map(
              (s) =>
                `<option value="${esc(s.id)}" data-price="${esc(s.list_price_net || "")}" data-months="${esc(s.default_months || 1)}"${s.id === d.service_id ? " selected" : ""}>${esc(s.name)}${s.list_price_net ? ` · ${esc(fmtMoney(s.list_price_net))}${s.billing === "monthly" ? " לחודש" : ""}` : ""}</option>`,
            )
            .join("")}</select></label>
        <label class="modal-field-label">שם העסקה<input name="title" maxlength="255" value="${esc(d.title || "")}" placeholder="ברירת מחדל: שם השירות" /></label>
        <div class="growth-form-row">
          <label class="modal-field-label">מחיר לפני מע״מ<input name="price_net" type="number" min="0" step="0.01" value="${esc(d.price_net || "")}" /></label>
          ${deal ? "" : `<label class="modal-field-label">סטטוס<select name="status">${options({ open: "פתוחה", won: "נסגרה" }, "open")}</select></label>`}
          <label class="modal-field-label">צפי סגירה<input name="expected_close_date" type="date" value="${esc(d.expected_close_date || "")}" /></label>
        </div>
        <label class="modal-field-label">קמפיין<select name="campaign_id">${k.campaignOptions(d.campaign_id || "", prefill.lead_id ? "כמו בליד" : "ללא")}</select></label>
        <label class="modal-field-label">תנאי תשלום<input name="payment_terms" maxlength="2000" value="${esc(d.payment_terms || "")}" placeholder="למשל: 50% במקדמה, 50% בסיום" /></label>
        <label class="modal-field-label">הערות<textarea name="notes" rows="2" maxlength="5000">${esc(d.notes || "")}</textarea></label>
        <div class="modal-actions"><button type="submit" class="btn btn--primary">שמירה</button></div>
      </form>`);
    const form = card.querySelector("#growth-deal-form");
    const serviceSelect = form.querySelector("[name=service_id]");
    serviceSelect.addEventListener("change", () => {
      const opt = serviceSelect.selectedOptions[0];
      const priceInput = form.querySelector("[name=price_net]");
      if (opt && opt.dataset.price) {
        priceInput.value = (Number(opt.dataset.price) * Number(opt.dataset.months || 1)).toFixed(2);
      }
    });
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const data = new FormData(form);
      const payload = {
        client_id: data.get("client_id") || null,
        service_id: data.get("service_id") || null,
        title: k.nullIfBlank(data.get("title")),
        price_net: k.nullIfBlank(data.get("price_net")),
        expected_close_date: data.get("expected_close_date") || null,
        campaign_id: data.get("campaign_id") || null,
        payment_terms: k.nullIfBlank(data.get("payment_terms")),
        notes: k.nullIfBlank(data.get("notes")),
      };
      let detail;
      if (deal) {
        if (!payload.title) delete payload.title;
        if (!payload.price_net) delete payload.price_net;
        detail = await patch(`/deals/${deal.id}`, payload);
      } else {
        payload.status = data.get("status") || "open";
        if (prefill.lead_id) payload.lead_id = prefill.lead_id;
        if (program && !prefill.lead_id) payload.program_id = program.id;
        detail = await post("/deals", payload);
      }
      toast(deal ? "העסקה עודכנה" : "העסקה נוצרה");
      openDealDetail(detail.deal.id);
    });
  }

  // --- deal detail ---------------------------------------------------------
  async function openDealDetail(dealId) {
    const [detail, names, services] = await Promise.all([
      call(`/deals/${dealId}`),
      clientNames(),
      loadServices(),
    ]);
    const d = detail.deal;
    const service = services.find((s) => s.id === d.service_id);
    const gi = detail.links.filter((l) => l.source === "green_invoice" && !l.archived_at);
    const closed = d.status === "cancelled";
    const linkRow = (l) => {
      const state_ = l.archived_at
        ? "שיוך בוטל"
        : l.reconciled_with_id
          ? "הותאם לחשבונית ירוקה (לא נספר שוב)"
          : l.counts_as_collection
            ? "נספר כגבייה"
            : l.counts_as_credit
              ? "נספר כזיכוי"
              : "לא נספר";
      const reconcileTargets = gi.filter((g) => g.kind === l.kind);
      return `<li class="${l.archived_at ? "growth-muted" : ""}">
        <span class="growth-chip growth-kind--${esc(l.kind)}">${esc(KIND_LABELS[l.kind])}</span>
        <strong>${esc(fmtMoney(l.amount_net))}</strong> <span class="growth-muted">(${esc(fmtMoney(l.amount_gross))} כולל מע״מ)</span>
        · ${esc(fmtDate(l.paid_at))} · ${l.source === "manual" ? "ידני" : `חשבונית ירוקה ${esc(l.document_number || "")}`}
        <div class="growth-small">${esc(state_)}${l.reference ? ` · ${esc(l.reference)}` : ""}</div>
        ${
          !l.archived_at
            ? `<div class="growth-inline-actions">
                ${
                  l.source === "manual" && !l.reconciled_with_id && reconcileTargets.length
                    ? `<select data-reconcile-target>${reconcileTargets
                        .map((g) => `<option value="${esc(g.id)}">${esc(g.document_number || "")} · ${esc(fmtMoney(g.amount_gross))}</option>`)
                        .join("")}</select>
                       <button type="button" class="btn btn--ghost btn--small" data-reconcile="${esc(l.id)}">התאמה</button>`
                    : ""
                }
                <button type="button" class="btn btn--ghost btn--small" data-unlink="${esc(l.id)}">ביטול שיוך</button>
              </div>`
            : ""
        }
      </li>`;
    };
    const card = k.openModal(
      `
      <div class="growth-detail-head">
        <h3>${esc(d.title)} <span class="growth-chip growth-deal--${esc(d.status)}">${esc(DEAL_STATUS_LABELS[d.status])}</span></h3>
        <div class="growth-detail-actions">
          ${closed ? "" : `<button type="button" class="btn btn--ghost btn--small" id="gdd-edit">עריכה</button>`}
          <button type="button" class="btn btn--ghost btn--small" id="gdd-archive">${d.archived_at ? "החזרה מארכיון" : "ארכיון"}</button>
          <button type="button" class="btn btn--ghost btn--small" data-close>סגירה</button>
        </div>
      </div>
      ${totalsGrid(detail.totals)}
      <div class="growth-detail-grid">
        <div class="growth-detail-col">
          <dl class="growth-dl">
            <dt>לקוח</dt><dd>${esc(names[d.client_id] || "—")}</dd>
            <dt>שירות</dt><dd>${esc(service ? service.name : "—")}</dd>
            <dt>מקור</dt><dd>${esc(k.SOURCE_LABELS[d.source] || "ללא שיוך")}${d.campaign_id ? ` · ${esc(k.campaignName(d.campaign_id))}` : ""}</dd>
            <dt>מע״מ</dt><dd>${esc((Number(d.vat_rate) * 100).toFixed(0))}%</dd>
            <dt>צפי סגירה</dt><dd>${esc(fmtDate(d.expected_close_date))}</dd>
            <dt>נסגרה</dt><dd>${esc(fmtDate(d.closed_at))}</dd>
            ${d.payment_terms ? `<dt>תנאי תשלום</dt><dd>${esc(d.payment_terms)}</dd>` : ""}
            ${d.cancel_reason ? `<dt>סיבת ביטול</dt><dd>${esc(d.cancel_reason)}</dd>` : ""}
            ${d.notes ? `<dt>הערות</dt><dd class="growth-pre">${esc(d.notes)}</dd>` : ""}
          </dl>
          ${
            closed
              ? ""
              : `<h4>סטטוס</h4>
            <div class="growth-form">
              <div class="growth-form-row">
                <select id="gdd-status">${options({ open: "פתוחה", won: "נסגרה", lost: "אבדה" }, d.status)}</select>
                <button type="button" class="btn btn--primary btn--small" id="gdd-status-save">עדכון</button>
              </div>
              <div class="growth-form-row">
                <input id="gdd-cancel-reason" placeholder="סיבת ביטול" maxlength="2000" />
                <button type="button" class="btn btn--ghost btn--small" id="gdd-cancel">ביטול עסקה</button>
              </div>
            </div>`
          }

          <h4>לוח תשלומים</h4>
          <div class="growth-form" id="gdd-schedule">
            ${detail.schedule
              .map(
                (s) => `<div class="growth-form-row" data-schedule-row>
                  <input type="date" data-due value="${esc(s.due_date)}" aria-label="מועד" />
                  <input type="number" min="0" step="0.01" data-amount value="${esc(s.amount_net)}" aria-label="סכום לפני מע״מ" />
                  <input data-desc value="${esc(s.description || "")}" placeholder="תיאור" maxlength="500" />
                  <button type="button" class="btn btn--ghost btn--small" data-remove-row>הסרה</button></div>`,
              )
              .join("")}
            <div class="growth-form-row">
              <button type="button" class="btn btn--ghost btn--small" id="gdd-add-row">+ תשלום</button>
              <button type="button" class="btn btn--primary btn--small" id="gdd-schedule-save">שמירת לוח</button>
              <span class="growth-muted growth-small">מתוכנן: ${esc(fmtMoney(detail.totals.scheduled_net))}</span>
            </div>
          </div>

          <h4>עלויות ביצוע</h4>
          <ul class="growth-timeline">
            ${
              detail.costs.length
                ? detail.costs
                    .map(
                      (c) => `<li>${esc(COST_LABELS[c.kind])}: <strong>${esc(fmtMoney(c.amount_net))}</strong>
                        ${c.hours ? `<span class="growth-muted">(${esc(c.hours)} ש׳ × ${esc(fmtMoney(c.hourly_value))})</span>` : ""}
                        ${c.description ? ` · ${esc(c.description)}` : ""}
                        <button type="button" class="btn btn--ghost btn--small" data-del-cost="${esc(c.id)}">מחיקה</button></li>`,
                    )
                    .join("")
                : `<li class="growth-muted">לא הוזנו עלויות, ולכן רווחיות לא מוצגת.</li>`
            }
          </ul>
          <form class="growth-form" id="gdd-cost-form">
            <div class="growth-form-row">
              <select name="kind">${options(COST_LABELS, "hours")}</select>
              <input name="hours" type="number" min="0" step="0.25" placeholder="שעות" />
              <input name="amount_net" type="number" min="0" step="0.01" placeholder="סכום (להוצאה)" />
            </div>
            <input name="description" maxlength="500" placeholder="תיאור (לא חובה)" />
            <button type="submit" class="btn btn--ghost btn--small">הוספת עלות</button>
            <p class="growth-muted growth-small">שעות מחושבות לפי 250 ₪ לשעה, אלא אם הוגדר אחרת בתוכנית.</p>
          </form>
        </div>

        <div class="growth-detail-col">
          <h4>גבייה ומסמכים</h4>
          <ul class="growth-timeline">${detail.links.length ? detail.links.map(linkRow).join("") : `<li class="growth-muted">עדיין לא שויכו תשלומים.</li>`}</ul>

          <h4>שיוך מסמך מחשבונית ירוקה</h4>
          <div class="growth-toolbar">
            <label class="growth-inline-label">מתאריך <input type="date" id="gdd-from" value="${esc(daysAgoIso(90))}" /></label>
            <label class="growth-inline-label">עד <input type="date" id="gdd-to" value="${esc(todayIso())}" /></label>
            <button type="button" class="btn btn--ghost btn--small" id="gdd-load-docs">חיפוש מסמכים של הלקוח</button>
          </div>
          <div id="gdd-candidates" class="growth-leads"></div>

          <h4>תשלום ידני</h4>
          <form class="growth-form" id="gdd-manual-form">
            <div class="growth-form-row">
              <input name="amount_gross" type="number" min="0" step="0.01" required placeholder="סכום כולל מע״מ" />
              <input name="paid_at" type="date" required value="${esc(todayIso())}" />
            </div>
            <input name="reference" maxlength="500" placeholder="אסמכתה (העברה, צ׳ק...)" />
            <button type="submit" class="btn btn--ghost btn--small">רישום תשלום ידני</button>
            <p class="growth-muted growth-small">רשומה ידנית מסומנת ונספרת עד שמתאימים אותה לקבלה מחשבונית ירוקה.</p>
          </form>

          <h4>זיכוי</h4>
          <form class="growth-form" id="gdd-credit-form">
            <div class="growth-form-row">
              <input name="amount_net" type="number" min="0" step="0.01" required placeholder="סכום לפני מע״מ" />
              <input name="credited_at" type="date" required value="${esc(todayIso())}" />
            </div>
            <input name="reference" maxlength="500" placeholder="סיבה / אסמכתה" />
            <button type="submit" class="btn btn--ghost btn--small">רישום זיכוי</button>
          </form>
        </div>
      </div>`,
      true,
    );

    const refresh = async (message) => {
      if (message) toast(message);
      await openDealDetail(d.id);
      if (k.state.tab === "deals" || k.state.tab === "collections") {
        const tabBody = document.getElementById("growth-tab-body");
        if (k.state.tab === "deals") loadDeals(tabBody);
        else renderCollectionsTab(tabBody);
      }
    };
    const on = (selector, event, handler) => {
      const el = card.querySelector(selector);
      if (el) el.addEventListener(event, handler);
    };

    on("#gdd-edit", "click", () => openDealForm(d, {}));
    on("#gdd-archive", "click", async () => {
      await post(`/deals/${d.id}/archive`, { archived: !d.archived_at });
      await refresh(d.archived_at ? "העסקה הוחזרה" : "העסקה הועברה לארכיון");
    });
    on("#gdd-status-save", "click", async () => {
      await post(`/deals/${d.id}/status`, { status: card.querySelector("#gdd-status").value });
      await refresh("הסטטוס עודכן");
    });
    on("#gdd-cancel", "click", async () => {
      const reason = card.querySelector("#gdd-cancel-reason").value.trim();
      if (!reason) {
        toast("חובה לציין סיבת ביטול", true);
        return;
      }
      await post(`/deals/${d.id}/cancel`, { reason });
      await refresh("העסקה בוטלה");
    });

    const scheduleBox = card.querySelector("#gdd-schedule");
    const bindRemove = (root) =>
      root.querySelectorAll("[data-remove-row]").forEach((btn) =>
        btn.addEventListener("click", () => btn.closest("[data-schedule-row]").remove()),
      );
    bindRemove(scheduleBox);
    on("#gdd-add-row", "click", () => {
      const row = document.createElement("div");
      row.className = "growth-form-row";
      row.setAttribute("data-schedule-row", "");
      row.innerHTML = `<input type="date" data-due aria-label="מועד" />
        <input type="number" min="0" step="0.01" data-amount aria-label="סכום לפני מע״מ" />
        <input data-desc placeholder="תיאור" maxlength="500" />
        <button type="button" class="btn btn--ghost btn--small" data-remove-row>הסרה</button>`;
      scheduleBox.insertBefore(row, scheduleBox.lastElementChild);
      bindRemove(row);
    });
    on("#gdd-schedule-save", "click", async () => {
      const items = [...scheduleBox.querySelectorAll("[data-schedule-row]")]
        .map((row) => ({
          due_date: row.querySelector("[data-due]").value,
          amount_net: row.querySelector("[data-amount]").value,
          description: k.nullIfBlank(row.querySelector("[data-desc]").value),
        }))
        .filter((i) => i.due_date && i.amount_net);
      await put(`/deals/${d.id}/schedule`, { items });
      await refresh("לוח התשלומים נשמר");
    });

    card.querySelectorAll("[data-del-cost]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        await del(`/deals/${d.id}/costs/${btn.dataset.delCost}`);
        await refresh("העלות נמחקה");
      }),
    );
    on("#gdd-cost-form", "submit", async (event) => {
      event.preventDefault();
      const data = new FormData(event.target);
      const kind = data.get("kind");
      const payload = { kind, description: k.nullIfBlank(data.get("description")) };
      if (kind === "hours") payload.hours = k.nullIfBlank(data.get("hours"));
      else payload.amount_net = k.nullIfBlank(data.get("amount_net"));
      await post(`/deals/${d.id}/costs`, payload);
      await refresh("העלות נוספה");
    });

    card.querySelectorAll("[data-unlink]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        await post(`/payments/${btn.dataset.unlink}/archive`);
        await refresh("השיוך בוטל");
      }),
    );
    card.querySelectorAll("[data-reconcile]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        const target = btn.parentElement.querySelector("[data-reconcile-target]").value;
        await post(`/payments/${btn.dataset.reconcile}/reconcile`, { with_link_id: target });
        await refresh("הרשומה הידנית הותאמה ולא תיספר שוב");
      }),
    );
    on("#gdd-load-docs", "click", () =>
      renderCandidates(
        card.querySelector("#gdd-candidates"),
        card.querySelector("#gdd-from").value,
        card.querySelector("#gdd-to").value,
        d,
        () => refresh(),
      ),
    );
    on("#gdd-manual-form", "submit", async (event) => {
      event.preventDefault();
      const data = new FormData(event.target);
      await post("/payments/manual", {
        deal_id: d.id,
        amount_gross: data.get("amount_gross"),
        paid_at: data.get("paid_at"),
        reference: k.nullIfBlank(data.get("reference")),
      });
      await refresh("התשלום נרשם");
    });
    on("#gdd-credit-form", "submit", async (event) => {
      event.preventDefault();
      const data = new FormData(event.target);
      await post(`/deals/${d.id}/credit`, {
        amount_net: data.get("amount_net"),
        credited_at: data.get("credited_at"),
        reference: k.nullIfBlank(data.get("reference")),
      });
      await refresh("הזיכוי נרשם");
    });
  }

  // --- service catalog -----------------------------------------------------
  async function openServicesModal() {
    const services = await loadServices(true);
    const card = k.openModal(`
      <div class="growth-detail-head"><h3>קטלוג שירותים</h3>
        <button type="button" class="btn btn--ghost btn--small" data-close>סגירה</button></div>
      <p class="growth-muted growth-small">מחירים לפני מע״מ. המחיר בפועל נשמר בכל עסקה וניתן לשינוי שם.</p>
      ${
        services.length
          ? ""
          : `<button type="button" class="btn btn--primary btn--small" id="gsv-defaults">טעינת קטלוג ברירת המחדל (5 שירותים)</button>`
      }
      <div class="growth-leads">
        ${services
          .map(
            (s) => `<div class="growth-form-row growth-service-row" data-service="${esc(s.id)}">
              <strong>${esc(s.name)}</strong>
              <input type="number" min="0" step="0.01" data-price value="${esc(s.list_price_net || "")}" placeholder="תמחור פרטני" aria-label="מחיר" />
              <span class="growth-muted">${esc(BILLING_LABELS[s.billing])}${s.default_months ? ` · ${esc(s.default_months)} חודשים` : ""}</span>
              <label class="growth-check"><input type="checkbox" data-active${s.is_active ? " checked" : ""} /> פעיל</label>
              <button type="button" class="btn btn--ghost btn--small" data-save>שמירה</button>
            </div>`,
          )
          .join("")}
      </div>
      <h4>שירות חדש</h4>
      <form class="growth-form" id="gsv-form">
        <div class="growth-form-row">
          <input name="name" required maxlength="255" placeholder="שם" />
          <input name="code" required maxlength="64" pattern="[a-z0-9_\\-]+" placeholder="קוד באנגלית (למשל menu_audit)" />
        </div>
        <div class="growth-form-row">
          <input name="list_price_net" type="number" min="0" step="0.01" placeholder="מחיר לפני מע״מ" />
          <select name="billing">${options(BILLING_LABELS, "one_time")}</select>
          <input name="default_months" type="number" min="1" max="60" placeholder="חודשים (לחודשי)" />
        </div>
        <button type="submit" class="btn btn--primary btn--small">הוספה</button>
      </form>`);
    const defaults = card.querySelector("#gsv-defaults");
    if (defaults) {
      defaults.addEventListener("click", async () => {
        await post("/services/load-defaults");
        toast("הקטלוג נטען");
        openServicesModal();
      });
    }
    card.querySelectorAll("[data-service]").forEach((row) =>
      row.querySelector("[data-save]").addEventListener("click", async () => {
        await patch(`/services/${row.dataset.service}`, {
          list_price_net: k.nullIfBlank(row.querySelector("[data-price]").value),
          is_active: row.querySelector("[data-active]").checked,
        });
        toast("השירות עודכן");
        loadServices(true);
      }),
    );
    card.querySelector("#gsv-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const data = new FormData(event.target);
      await post("/services", {
        name: data.get("name").trim(),
        code: data.get("code").trim(),
        list_price_net: k.nullIfBlank(data.get("list_price_net")),
        billing: data.get("billing"),
        default_months: k.nullIfBlank(data.get("default_months")),
      });
      toast("השירות נוסף");
      openServicesModal();
    });
  }

  // --- lead detail: deals of this lead -------------------------------------
  G.onLeadDetail(async (container, lead) => {
    if (!container) return;
    container.innerHTML = `<h4>עסקאות</h4><div class="growth-form" id="gld-deals"><span class="growth-muted">טוען...</span></div>`;
    const box = container.querySelector("#gld-deals");
    const page = await call(`/deals?lead_id=${encodeURIComponent(lead.id)}&include_archived=true`);
    box.innerHTML = `
      ${page.items
        .map(
          (i) => `<button type="button" class="btn btn--ghost btn--small" data-open-deal="${esc(i.deal.id)}">${esc(i.deal.title)} · ${esc(DEAL_STATUS_LABELS[i.deal.status])} · ${esc(fmtMoney(i.totals.value_net))}</button>`,
        )
        .join("")}
      ${
        lead.client_id
          ? `<button type="button" class="btn btn--primary btn--small" id="gld-new">+ עסקה מהליד</button>`
          : `<p class="growth-muted growth-small">כדי לפתוח עסקה צריך קודם לקשר או להמיר את הליד ללקוח.</p>`
      }`;
    box.querySelectorAll("[data-open-deal]").forEach((btn) =>
      btn.addEventListener("click", () => openDealDetail(btn.dataset.openDeal)),
    );
    const newBtn = box.querySelector("#gld-new");
    if (newBtn) {
      newBtn.addEventListener("click", () =>
        openDealForm(null, {
          lead_id: lead.id,
          lead_name: lead.business_name || lead.name,
          client_id: lead.client_id,
        }),
      );
    }
  });

  G.registerTab("deals", "עסקאות", renderDealsTab);
  G.registerTab("collections", "גבייה", renderCollectionsTab);
})();
