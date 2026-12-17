// GROWTH module UI — stage 3: marketing expenses, budgets and targets.
//
// Plugs into growth.js through `GrowthModule.registerTab` and reuses its
// helpers (`GrowthModule.kit`). Budgets and targets are never hard-coded:
// Almog enters them, and every save writes a new version with history.

(function () {
  "use strict";

  if (!window.GrowthModule) return;
  const G = window.GrowthModule;
  const k = G.kit;
  const { esc, fmtMoney, fmtDate, options, toast, post, patch, call } = k;

  const EXPENSE_TYPE_LABELS = {
    media: "מדיה",
    management: "ניהול",
    creative: "קריאייטיב",
    tools: "כלים",
    other: "אחר",
  };
  const PAYMENT_STATUS_LABELS = { unpaid: "לא שולם", partial: "שולם חלקית", paid: "שולם" };
  const METRICS = [
    { id: "leads", label: "לידים", money: false },
    { id: "relevant_leads", label: "לידים רלוונטיים", money: false },
    { id: "conversations", label: "שיחות או פגישות", money: false },
    { id: "deals_won", label: "עסקאות שנסגרו", money: false },
    { id: "deal_value_net", label: "שווי עסקאות", money: true },
    { id: "collected_net", label: "גבייה בפועל", money: true },
    { id: "cpl_net", label: "CPL (תקרה)", money: true },
    { id: "budget_media_net", label: "תקציב מדיה", money: true },
    { id: "budget_management_net", label: "תקציב ניהול", money: true },
  ];
  const METRIC_LABELS = Object.fromEntries(METRICS.map((m) => [m.id, m.label]));

  const state = { filters: { type: "", status: "", archived: false } };

  const todayIso = () => new Date().toISOString().slice(0, 10);
  const pct = (ratio) => (ratio == null ? "—" : `${Math.round(Number(ratio) * 100)}%`);

  function periodLabel(period) {
    if (period === "program") return "כל התוכנית";
    const m = /^month_(\d+)$/.exec(period);
    return m ? `חודש ${m[1]}` : period;
  }

  function periodsFor(program) {
    const months = Math.max(1, Math.ceil(program.duration_days / 30));
    return ["program", ...Array.from({ length: months }, (_, i) => `month_${i + 1}`)];
  }

  function needProgram(body) {
    const program = k.currentProgram();
    if (!program) {
      body.innerHTML = `<div class="empty-state">בחר תוכנית צמיחה למעלה כדי לראות תקציב ויעדים.</div>`;
    }
    return program;
  }

  function bar(ratio, over) {
    if (ratio == null) return "";
    const width = Math.min(Number(ratio) * 100, 100);
    return `<div class="growth-bar${over ? " growth-bar--over" : ""}"><span style="width:${width.toFixed(1)}%"></span></div>`;
  }

  // --- budget tab ----------------------------------------------------------
  async function renderBudgetTab(body) {
    const program = needProgram(body);
    if (!program) return;
    const f = state.filters;
    const query = new URLSearchParams({ program_id: program.id, limit: "200" });
    if (f.type) query.set("expense_type", f.type);
    if (f.status) query.set("payment_status", f.status);
    if (f.archived) query.set("include_archived", "true");
    const [summary, page] = await Promise.all([
      call(`/programs/${encodeURIComponent(program.id)}/budget`),
      call(`/expenses?${query}`),
    ]);
    const c = summary.commitments;
    body.innerHTML = `
      <div class="growth-toolbar">
        <button type="button" class="btn btn--primary" id="gb-new">+ הוצאה</button>
        <button type="button" class="btn btn--ghost" id="gb-targets">עריכת תקציב ויעדים</button>
      </div>
      ${summary.targets_version ? "" : `<p class="growth-muted">עדיין לא הוזן תקציב. התקציב נקבע בלשונית "יעדים" (תקציב מדיה ותקציב ניהול לכל חודש).</p>`}
      <h3 class="growth-section-title">תקציב מול ביצוע (צבירה לפני מע״מ)</h3>
      <div class="growth-budget-windows">${summary.windows.map(windowCard).join("")}</div>

      <h3 class="growth-section-title">התחייבויות מול תשלומים (כולל מע״מ)</h3>
      <div class="growth-kpis">
        <div class="growth-kpi"><span>סך התחייבויות</span><strong>${esc(fmtMoney(c.committed_gross))}</strong></div>
        <div class="growth-kpi growth-kpi--good"><span>שולם</span><strong>${esc(fmtMoney(c.paid_gross))}</strong></div>
        <div class="growth-kpi${Number(c.unpaid_gross) > 0 ? " growth-kpi--warn" : ""}"><span>טרם שולם</span><strong>${esc(fmtMoney(c.unpaid_gross))}</strong></div>
      </div>
      ${c.overdue.length ? `<p class="growth-alert">באיחור: ${c.overdue.map(expenseLabel).join(" · ")}</p>` : ""}
      ${c.upcoming.length ? `<p class="growth-muted">לחיוב ב-${esc(c.upcoming_days)} הימים הקרובים: ${c.upcoming.map(expenseLabel).join(" · ")}</p>` : ""}

      ${
        summary.campaigns.length
          ? `<h3 class="growth-section-title">תקציב לפי קמפיין</h3>
        <div class="growth-leads">${summary.campaigns.map(campaignRow).join("")}</div>`
          : ""
      }

      <h3 class="growth-section-title">הוצאות שיווק</h3>
      <div class="growth-toolbar">
        <select id="gb-type">${options(EXPENSE_TYPE_LABELS, f.type, "כל הסוגים")}</select>
        <select id="gb-status">${options(PAYMENT_STATUS_LABELS, f.status, "כל מצבי התשלום")}</select>
        <label class="growth-check"><input type="checkbox" id="gb-archived"${f.archived ? " checked" : ""} /> כולל ארכיון</label>
      </div>
      <div class="growth-leads" id="gb-list">${
        page.items.length
          ? page.items.map(expenseRow).join("")
          : `<div class="empty-state">אין הוצאות להצגה. הוצאת מדיה מוזנת ידנית בכפתור "+ הוצאה".</div>`
      }</div>`;

    body.querySelector("#gb-new").addEventListener("click", () => openExpenseForm(null, body));
    body.querySelector("#gb-targets").addEventListener("click", () => {
      document.querySelector('#growth-view [data-tab="targets"]')?.click();
    });
    const refilter = () => {
      f.type = body.querySelector("#gb-type").value;
      f.status = body.querySelector("#gb-status").value;
      f.archived = body.querySelector("#gb-archived").checked;
      renderBudgetTab(body);
    };
    ["#gb-type", "#gb-status", "#gb-archived"].forEach((sel) =>
      body.querySelector(sel).addEventListener("change", refilter),
    );
    const byId = Object.fromEntries(page.items.map((e) => [e.id, e]));
    body.querySelectorAll("[data-expense]").forEach((row) =>
      row.addEventListener("click", () => openExpenseForm(byId[row.dataset.expense], body)),
    );
  }

  function windowCard(w) {
    const line = (l) => `
      <div class="growth-budget-line">
        <span>${esc(EXPENSE_TYPE_LABELS[l.expense_type])}</span>
        <span>${esc(fmtMoney(l.accrued_net))}${l.budget_net != null ? ` מתוך ${esc(fmtMoney(l.budget_net))}` : " · אין תקציב"}</span>
        <span class="${l.over_budget ? "growth-due" : "growth-muted"}">${esc(pct(l.utilization))}</span>
        ${bar(l.utilization, l.over_budget)}
      </div>`;
    return `<div class="growth-budget-card${w.over_budget ? " growth-budget-card--over" : ""}">
      <div class="growth-budget-head"><strong>${esc(periodLabel(w.period))}</strong>
        <span class="growth-muted growth-small">${esc(fmtDate(w.start))} עד ${esc(fmtDate(w.end))}</span>
        ${w.over_budget ? `<span class="growth-chip growth-chip--warn">חריגת תקציב</span>` : ""}</div>
      ${w.lines.map(line).join("")}
      ${Number(w.other_net) ? `<div class="growth-budget-line"><span>הוצאות אחרות</span><span>${esc(fmtMoney(w.other_net))}</span></div>` : ""}
      <div class="growth-budget-line growth-budget-total"><span>סה״כ</span>
        <span>${esc(fmtMoney(w.total_accrued_net))}${w.total_budget_net != null ? ` מתוך ${esc(fmtMoney(w.total_budget_net))}` : ""}</span>
        <span>${esc(pct(w.utilization))}</span></div>
    </div>`;
  }

  function campaignRow(r) {
    return `<div class="growth-lead-row growth-budget-campaign">
      <span class="growth-lead-main"><strong>${esc(r.name)}</strong></span>
      <span class="growth-lead-meta">הוצא: ${esc(fmtMoney(r.spent_net))}</span>
      <span class="growth-lead-meta">${r.planned_budget_net != null ? `תקציב: ${esc(fmtMoney(r.planned_budget_net))}` : "ללא תקציב מתוכנן"}</span>
      <span class="growth-lead-meta${r.over_budget ? " growth-due" : ""}">${esc(pct(r.utilization))}</span>
      ${bar(r.utilization, r.over_budget)}
    </div>`;
  }

  function expenseLabel(e) {
    const what = e.description || EXPENSE_TYPE_LABELS[e.expense_type];
    return `${esc(what)} ${esc(fmtMoney(e.unpaid_gross))}${e.charge_date ? ` (${esc(fmtDate(e.charge_date))})` : ""}`;
  }

  function expenseRow(e) {
    const statusClass =
      e.payment_status === "paid" ? "growth-kind--receipt" : e.overdue ? "growth-chip--warn" : "";
    return `<button type="button" class="growth-lead-row growth-expense-row${e.archived_at ? " growth-lead-row--archived" : ""}" data-expense="${esc(e.id)}">
      <span class="growth-lead-main"><strong>${esc(EXPENSE_TYPE_LABELS[e.expense_type])}</strong>
        <span class="growth-muted">${esc(e.description || "")}${e.campaign_id ? ` · ${esc(k.campaignName(e.campaign_id))}` : ""}</span></span>
      <span class="growth-chip ${statusClass}">${esc(e.overdue ? "באיחור" : PAYMENT_STATUS_LABELS[e.payment_status])}</span>
      <span class="growth-lead-meta">${esc(fmtDate(e.period_start))}${e.period_end !== e.period_start ? ` עד ${esc(fmtDate(e.period_end))}` : ""}</span>
      <span class="growth-lead-meta">לפני מע״מ: ${esc(fmtMoney(e.amount_net))}</span>
      <span class="growth-lead-meta">לחיוב: ${esc(fmtMoney(e.amount_gross))}</span>
      <span class="growth-lead-meta">שולם: ${esc(fmtMoney(e.paid_amount || 0))}</span>
    </button>`;
  }

  function openExpenseForm(expense, tabBody) {
    const e = expense || {};
    const program = k.currentProgram();
    const card = k.openModal(`
      <div class="growth-detail-head"><h3>${expense ? "עריכת הוצאה" : "הוצאת שיווק חדשה"}</h3>
        <button type="button" class="btn btn--ghost btn--small" data-close>סגירה</button></div>
      <form class="growth-form" id="growth-expense-form">
        <div class="growth-form-row">
          <label class="modal-field-label">סוג הוצאה *<select name="expense_type" required>${options(EXPENSE_TYPE_LABELS, e.expense_type || "media")}</select></label>
          <label class="modal-field-label">קמפיין<select name="campaign_id">${k.campaignOptions(e.campaign_id || "", "ללא")}</select></label>
        </div>
        <label class="modal-field-label">תיאור<input name="description" maxlength="2000" value="${esc(e.description || "")}" placeholder="למשל: דמי ניהול חודש 1" /></label>
        <div class="growth-form-row">
          <label class="modal-field-label">תקופה מ- *<input name="period_start" type="date" required value="${esc(e.period_start || program.start_date)}" /></label>
          <label class="modal-field-label">עד<input name="period_end" type="date" value="${esc(e.period_end || "")}" /></label>
        </div>
        <div class="growth-form-row">
          <label class="modal-field-label">סכום לפני מע״מ *<input name="amount_net" type="number" min="0" step="0.01" required value="${esc(e.amount_net || "")}" /></label>
          <label class="modal-field-label">מע״מ<input name="vat_amount" type="number" min="0" step="0.01" value="${esc(e.vat_amount || "")}" placeholder="לפי שיעור המע״מ של התוכנית" /></label>
          <label class="modal-field-label">מועד חיוב<input name="charge_date" type="date" value="${esc(e.charge_date || "")}" /></label>
        </div>
        <div class="growth-form-row">
          <label class="modal-field-label">סכום ששולם (כולל מע״מ)<input name="paid_amount" type="number" min="0" step="0.01" value="${esc(e.paid_amount || "")}" /></label>
          <label class="modal-field-label">מועד תשלום<input name="paid_date" type="date" value="${esc(e.paid_date || "")}" /></label>
        </div>
        <label class="modal-field-label">אסמכתה<input name="reference" maxlength="500" value="${esc(e.reference || "")}" placeholder="מספר חשבונית או אישור" /></label>
        <div class="modal-actions">
          ${expense ? `<button type="button" class="btn btn--ghost" id="gb-archive">${e.archived_at ? "החזרה מהארכיון" : "העברה לארכיון"}</button>` : ""}
          ${expense && e.payment_status !== "paid" ? `<button type="button" class="btn btn--ghost" id="gb-paid">סימון כשולם במלואו</button>` : ""}
          <button type="submit" class="btn btn--primary">שמירה</button>
        </div>
      </form>`);
    const form = card.querySelector("#growth-expense-form");
    const done = () => {
      k.closeModal();
      renderBudgetTab(tabBody);
    };
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const data = new FormData(form);
      const payload = {
        expense_type: data.get("expense_type"),
        campaign_id: data.get("campaign_id") || null,
        description: k.nullIfBlank(data.get("description")),
        period_start: data.get("period_start"),
        period_end: data.get("period_end") || null,
        amount_net: data.get("amount_net"),
        vat_amount: k.nullIfBlank(data.get("vat_amount")),
        charge_date: data.get("charge_date") || null,
        paid_amount: k.nullIfBlank(data.get("paid_amount")),
        paid_date: data.get("paid_date") || null,
        reference: k.nullIfBlank(data.get("reference")),
      };
      if (expense) {
        if (!payload.period_end) delete payload.period_end;
        if (!payload.vat_amount) delete payload.vat_amount;
        await patch(`/expenses/${expense.id}`, payload);
      } else {
        await post("/expenses", { ...payload, program_id: program.id });
      }
      toast("ההוצאה נשמרה");
      done();
    });
    card.querySelector("#gb-archive")?.addEventListener("click", async () => {
      await post(`/expenses/${expense.id}/archive`, { archived: !e.archived_at });
      toast(e.archived_at ? "ההוצאה הוחזרה" : "ההוצאה הועברה לארכיון");
      done();
    });
    card.querySelector("#gb-paid")?.addEventListener("click", async () => {
      await patch(`/expenses/${expense.id}`, {
        paid_amount: e.amount_gross,
        paid_date: e.paid_date || todayIso(),
      });
      toast("סומן כשולם");
      done();
    });
  }

  // --- targets tab ---------------------------------------------------------
  async function renderTargetsTab(body) {
    const program = needProgram(body);
    if (!program) return;
    const base = `/programs/${encodeURIComponent(program.id)}/targets`;
    const [current, history] = await Promise.all([call(base), call(`${base}/history`)]);
    const periods = periodsFor(program);
    const value = (metric, period) =>
      current.entries.find((x) => x.metric === metric && x.period === period)?.target_value ?? "";
    body.innerHTML = `
      <p class="growth-muted">כל הסכומים לפני מע״מ. שמירה יוצרת גרסה חדשה, והגרסאות הקודמות נשמרות בהיסטוריה. שדה ריק מוחק את היעד בגרסה החדשה.</p>
      <form id="gt-form">
        <div class="growth-table-wrap"><table class="growth-targets">
          <thead><tr><th>מדד</th>${periods.map((p) => `<th>${esc(periodLabel(p))}</th>`).join("")}</tr></thead>
          <tbody>${METRICS.map(
            (m) => `<tr><th scope="row">${esc(m.label)}${m.money ? " ₪" : ""}</th>${periods
              .map(
                (p) =>
                  `<td><input type="number" min="0" step="${m.money ? "0.01" : "1"}" inputmode="decimal" data-metric="${m.id}" data-period="${p}" value="${esc(value(m.id, p))}" aria-label="${esc(`${m.label} ${periodLabel(p)}`)}" /></td>`,
              )
              .join("")}</tr>`,
          ).join("")}</tbody>
        </table></div>
        <label class="modal-field-label">הערה לגרסה<input name="note" maxlength="2000" placeholder="למשל: עדכון אחרי נקודת הבקרה של יום 14" /></label>
        <div class="modal-actions"><span class="growth-muted">גרסה נוכחית: ${esc(current.version || "אין")}</span>
          <button type="submit" class="btn btn--primary">שמירת גרסה חדשה</button></div>
      </form>
      <h3 class="growth-section-title">היסטוריית יעדים</h3>
      <div>${history.length ? history.map(versionRow).join("") : `<div class="empty-state">עדיין לא נשמרו יעדים.</div>`}</div>`;

    body.querySelector("#gt-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const targets = [];
      body.querySelectorAll("#gt-form input[data-metric]").forEach((input) => {
        const before = value(input.dataset.metric, input.dataset.period);
        const now = input.value.trim();
        if (now === "" && before === "") return;
        if (now !== "" && before !== "" && Number(now) === Number(before)) return;
        targets.push({
          metric: input.dataset.metric,
          period: input.dataset.period,
          target_value: now === "" ? null : now,
        });
      });
      if (!targets.length) {
        toast("לא בוצע שינוי");
        return;
      }
      const note = k.nullIfBlank(new FormData(event.target).get("note"));
      const saved = await post(base, { targets, note });
      toast(`נשמרה גרסה ${saved.version}`);
      renderTargetsTab(body);
    });
  }

  function versionRow(v) {
    const fmt = (e) => {
      const metric = METRICS.find((m) => m.id === e.metric);
      const shown =
        e.target_value == null ? "נמחק" : metric && metric.money ? fmtMoney(e.target_value) : Number(e.target_value);
      return `${esc(METRIC_LABELS[e.metric] || e.metric)} (${esc(periodLabel(e.period))}): ${esc(shown)}`;
    };
    return `<details class="growth-version">
      <summary><strong>גרסה ${esc(v.version)}</strong> · ${esc(fmtDate(v.created_at))}${v.note ? ` · ${esc(v.note)}` : ""}</summary>
      <ul>${v.entries.map((e) => `<li>${fmt(e)}</li>`).join("")}</ul>
    </details>`;
  }

  G.registerTab("budget", "תקציב", renderBudgetTab);
  G.registerTab("targets", "יעדים", renderTargetsTab);
})();
