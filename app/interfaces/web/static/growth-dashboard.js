// GROWTH module UI — stage 4: dashboard (KPIs and charts) and weekly review.
//
// Plugs into growth.js through `GrowthModule.registerTab` and reuses its
// helpers (`GrowthModule.kit`). Numbers come from /growth/programs/{id}/kpis
// and /charts; a missing value is shown as "—" with the reason, never 0.

(function () {
  "use strict";

  if (!window.GrowthModule) return;
  const G = window.GrowthModule;
  const k = G.kit;
  const { esc, fmtMoney, fmtDate, options, toast, post, patch, put, call } = k;

  const SOURCE_FILTER = { paid: "ממומן", organic: "אורגני", referral: "הפניה", direct: "ישיר", other: "אחר" };
  const METRIC_LABELS = {
    leads: "לידים",
    relevant_leads: "לידים רלוונטיים",
    conversations: "שיחות או פגישות",
    deals_won: "עסקאות שנסגרו",
    deal_value_net: "שווי עסקאות",
    collected_net: "גבייה בפועל",
    cpl_net: "CPL",
  };
  const MONEY_METRICS = new Set(["deal_value_net", "collected_net", "cpl_net"]);
  const CHECKPOINT_LABELS = {
    14: "נקודת בקרה יום 14: איכות לידים ומדיה",
    30: "נקודת בקרה יום 30: עסקאות, גבייה וכדאיות",
    60: "נקודת בקרה יום 60: החלטת המשך",
  };
  const QUALITY_LABELS = { unknown: "לא ידוע", low: "נמוכה", medium: "בינונית", high: "גבוהה" };

  const state = { f: { period: "program", source: "", campaign: "", service: "", from: "", to: "" } };

  const pct = (v) => (v == null ? "—" : `${(Number(v) * 100).toFixed(0)}%`);
  const num = (v) => (v == null ? "—" : Number(v).toLocaleString("he-IL", { maximumFractionDigits: 2 }));
  const todayIso = () => new Date().toISOString().slice(0, 10);

  function needProgram(body) {
    const program = k.currentProgram();
    if (!program) body.innerHTML = `<div class="empty-state">בחר תוכנית צמיחה למעלה כדי לראות את הסקירה.</div>`;
    return program;
  }

  function periodOptions(program, selected) {
    const months = Math.max(1, Math.ceil(program.duration_days / 30));
    const labels = { program: "כל התוכנית" };
    for (let i = 1; i <= months; i++) labels[`month_${i}`] = `חודש ${i}`;
    labels.custom = "טווח תאריכים";
    return options(labels, selected);
  }

  function filterQuery() {
    const f = state.f;
    const q = new URLSearchParams();
    if (f.period === "custom") {
      if (f.from) q.set("from", f.from);
      if (f.to) q.set("to", f.to);
    } else q.set("period", f.period);
    if (f.source) q.set("source", f.source);
    if (f.campaign) q.set("campaign_id", f.campaign);
    if (f.service) q.set("service_id", f.service);
    return q;
  }

  // --- tiles ---------------------------------------------------------------
  function tile(label, value, opts = {}) {
    return `<div class="growth-kpi${opts.cls ? ` ${opts.cls}` : ""}"${opts.note ? ` title="${esc(opts.note)}"` : ""}>
      <span>${esc(label)}</span><strong>${esc(value)}</strong>
      ${opts.sub ? `<small class="growth-muted">${esc(opts.sub)}</small>` : ""}
    </div>`;
  }

  function kv(label, kpi, format) {
    return tile(label, kpi.value == null ? "—" : format(kpi.value), { sub: kpi.note || "", note: kpi.note });
  }

  function attainmentRows(rows) {
    if (!rows.length) {
      return `<p class="growth-muted">אין יעדים לתקופה הזו. יעדים מוגדרים בלשונית "יעדים".</p>`;
    }
    return `<div class="growth-attain">${rows
      .map((r) => {
        const money = MONEY_METRICS.has(r.metric);
        const fmt = money ? fmtMoney : num;
        const ratio = Number(r.ratio);
        const good = r.lower_is_better ? ratio <= 1 : ratio >= 1;
        return `<div class="growth-budget-line">
          <span>${esc(METRIC_LABELS[r.metric] || r.metric)}</span>
          <span>${esc(fmt(r.actual))} מתוך ${esc(fmt(r.target))}${r.lower_is_better ? " (תקרה)" : ""}</span>
          <span class="${good ? "" : "growth-due"}">${esc(pct(r.ratio))}</span>
          <div class="growth-bar${!good && r.lower_is_better ? " growth-bar--over" : ""}"><span style="width:${Math.min(ratio * 100, 100).toFixed(1)}%"></span></div>
        </div>`;
      })
      .join("")}</div>`;
  }

  // --- charts (inline SVG, one series + a dashed target pace) --------------
  function lineChart(points, key, targetKey, label) {
    if (!points.length) return `<div class="empty-state">התוכנית עוד לא התחילה.</div>`;
    const W = 560, H = 200, L = 56, R = 12, T = 14, B = 26;
    const vals = points.map((p) => Number(p[key]));
    const targets = points.map((p) => (p[targetKey] == null ? null : Number(p[targetKey])));
    const max = Math.max(1, ...vals, ...targets.filter((v) => v != null));
    const x = (i) => L + (points.length === 1 ? 0 : (i * (W - L - R)) / (points.length - 1));
    const y = (v) => T + (H - T - B) * (1 - v / max);
    const path = (arr) =>
      arr.map((v, i) => (v == null ? "" : `${i === 0 || arr[i - 1] == null ? "M" : "L"}${x(i).toFixed(1)},${y(v).toFixed(1)}`)).join("");
    const ticks = [0, 0.5, 1].map((t) => max * t);
    const step = (W - L - R) / Math.max(points.length - 1, 1);
    const last = points.length - 1;
    return `<figure class="growth-chart">
      <figcaption>${esc(label)}</figcaption>
      <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(label)}" direction="ltr">
        ${ticks
          .map(
            (t) => `<line x1="${L}" x2="${W - R}" y1="${y(t)}" y2="${y(t)}" class="growth-chart-grid"/>
              <text x="${L - 6}" y="${y(t) + 4}" text-anchor="end" class="growth-chart-axis">${esc(fmtMoney(t))}</text>`,
          )
          .join("")}
        <text x="${L}" y="${H - 6}" class="growth-chart-axis">${esc(fmtDate(points[0].day))}</text>
        <text x="${W - R}" y="${H - 6}" text-anchor="end" class="growth-chart-axis">${esc(fmtDate(points[last].day))}</text>
        ${targets.some((v) => v != null) ? `<path d="${path(targets)}" class="growth-chart-target"/>` : ""}
        <path d="${path(vals)}" class="growth-chart-line"/>
        <circle cx="${x(last)}" cy="${y(vals[last])}" r="4" class="growth-chart-dot"/>
        ${points
          .map(
            (p, i) => `<rect x="${(x(i) - step / 2).toFixed(1)}" y="${T}" width="${Math.max(step, 4).toFixed(1)}" height="${H - T - B}" class="growth-chart-hit"><title>${esc(fmtDate(p.day))}: ${esc(fmtMoney(p[key]))}${p[targetKey] != null ? ` · קצב ליעד ${esc(fmtMoney(p[targetKey]))}` : ""}</title></rect>`,
          )
          .join("")}
      </svg>
      <div class="growth-chart-legend"><span class="growth-legend-line"></span> בפועל${targets.some((v) => v != null) ? ` <span class="growth-legend-target"></span> קצב ליעד` : ""}</div>
    </figure>`;
  }

  function weeklyBars(rows) {
    if (!rows.length) return "";
    const W = 560, H = 180, L = 56, R = 12, T = 14, B = 26;
    const max = Math.max(1, ...rows.map((r) => Number(r.deal_value_net)));
    const slot = (W - L - R) / rows.length;
    const bw = Math.min(36, slot - 2);
    const y = (v) => T + (H - T - B) * (1 - v / max);
    return `<figure class="growth-chart">
      <figcaption>שווי עסקאות לפי שבוע</figcaption>
      <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="שווי עסקאות לפי שבוע" direction="ltr">
        ${[0, 0.5, 1]
          .map((t) => `<line x1="${L}" x2="${W - R}" y1="${y(max * t)}" y2="${y(max * t)}" class="growth-chart-grid"/>
            <text x="${L - 6}" y="${y(max * t) + 4}" text-anchor="end" class="growth-chart-axis">${esc(fmtMoney(max * t))}</text>`)
          .join("")}
        ${rows
          .map((r, i) => {
            const cx = L + slot * i + slot / 2;
            const v = Number(r.deal_value_net);
            const h = Math.max(H - B - y(v), v > 0 ? 2 : 0);
            return `<g><rect x="${(cx - bw / 2).toFixed(1)}" y="${(H - B - h).toFixed(1)}" width="${bw.toFixed(1)}" height="${h.toFixed(1)}" rx="3" class="growth-chart-bar"/>
              <rect x="${(cx - slot / 2).toFixed(1)}" y="${T}" width="${slot.toFixed(1)}" height="${H - T - B}" class="growth-chart-hit"><title>שבוע ${r.week}: ${esc(fmtMoney(r.deal_value_net))}</title></rect>
              <text x="${cx.toFixed(1)}" y="${H - 8}" text-anchor="middle" class="growth-chart-axis">${r.week}</text></g>`;
          })
          .join("")}
      </svg>
    </figure>`;
  }

  function weeklyTable(rows) {
    if (!rows.length) return "";
    return `<div class="growth-table-wrap"><table class="growth-targets">
      <thead><tr><th>שבוע</th><th>תאריכים</th><th>לידים</th><th>רלוונטיים</th><th>עסקאות</th><th>שווי</th><th>גבייה</th><th>מדיה</th></tr></thead>
      <tbody>${rows
        .map(
          (r) => `<tr><td>${r.week}</td><td>${esc(fmtDate(r.start))}–${esc(fmtDate(r.end))}</td><td>${r.leads}</td><td>${r.relevant_leads}</td><td>${r.deals_won}</td><td>${esc(fmtMoney(r.deal_value_net))}</td><td>${esc(fmtMoney(r.collected_net))}</td><td>${esc(fmtMoney(r.media_spend_net))}</td></tr>`,
        )
        .join("")}</tbody></table></div>`;
  }

  // --- dashboard tab -------------------------------------------------------
  async function renderDashboardTab(body) {
    const program = needProgram(body);
    if (!program) return;
    const f = state.f;
    const services = await call("/services?include_inactive=true").catch(() => []);
    const q = filterQuery();
    const base = `/programs/${encodeURIComponent(program.id)}`;
    const [d, charts] = await Promise.all([call(`${base}/kpis?${q}`), call(`${base}/charts?${q}`)]);
    const kp = d.kpis;
    const p = d.position;
    body.innerHTML = `
      <div class="growth-toolbar">
        <select id="gk-period" aria-label="תקופה">${periodOptions(program, f.period)}</select>
        ${f.period === "custom" ? `<input type="date" id="gk-from" value="${esc(f.from)}" aria-label="מתאריך" /><input type="date" id="gk-to" value="${esc(f.to)}" aria-label="עד תאריך" />` : ""}
        <select id="gk-source" aria-label="מקור">${options(SOURCE_FILTER, f.source, "כל המקורות")}</select>
        <select id="gk-campaign" aria-label="קמפיין">${k.campaignOptions(f.campaign, "כל הקמפיינים")}</select>
        <select id="gk-service" aria-label="שירות">${options(Object.fromEntries(services.map((s) => [s.id, s.name])), f.service, "כל השירותים")}</select>
        <button type="button" class="btn btn--ghost" id="gk-alerts">ספי התראות</button>
      </div>
      <p class="growth-muted growth-small">${esc(fmtDate(d.start))} עד ${esc(fmtDate(d.end))} · יום ${d.days_elapsed} מתוך ${d.days_elapsed + d.days_remaining}, נותרו ${d.days_remaining} · כל הסכומים לפני מע״מ · שווי עסקאות אינו הכנסה חשבונאית${f.source && f.source !== "paid" ? " · הוצאות שיווק לא מוצגות בסינון מקור לא ממומן" : ""}</p>

      <div class="growth-kpis">
        ${tile("שווי עסקאות", fmtMoney(kp.deal_value_net), { sub: `${kp.deals_won} עסקאות` })}
        ${tile("גבייה בפועל", fmtMoney(kp.collected_net), { cls: "growth-kpi--good" })}
        ${tile("יתרת גבייה", fmtMoney(p.collection_balance_net), { cls: Number(p.collection_balance_net) > 0 ? "growth-kpi--warn" : "" })}
        ${tile("גבייה צפויה (30 יום)", fmtMoney(p.expected_collection_net))}
        ${tile("עסקאות פתוחות", String(p.open_deals), { sub: fmtMoney(p.open_deals_value_net) })}
        ${tile("יתרה תזרימית לאחר שיווק", fmtMoney(kp.cash_after_marketing_net), { sub: "גבייה פחות תשלומי שיווק, לא רווח" })}
      </div>

      <h3 class="growth-section-title">עמידה ביעדים</h3>
      ${d.period ? attainmentRows(d.attainment) : `<p class="growth-muted">עמידה ביעדים מוצגת לתקופה של התוכנית או לחודש, לא לטווח חופשי.</p>`}

      <h3 class="growth-section-title">לידים ומשפך</h3>
      <div class="growth-kpis">
        ${tile("לידים ייחודיים", String(kp.leads), { sub: `ממומנים ${kp.leads_paid} · אורגניים ${kp.leads_organic}` })}
        ${tile("לידים רלוונטיים", String(kp.relevant_leads), { sub: `ממומנים ${kp.relevant_paid}` })}
        ${tile("שיחות או פגישות", String(kp.conversations))}
        ${tile("לקוחות חדשים", String(kp.new_clients))}
        ${kv("שיעור רלוונטיות", kp.relevance_rate, pct)}
        ${kv("שיעור המרה", kp.conversion_rate, pct)}
      </div>
      <p class="growth-muted growth-small">איכות לידים: ${Object.entries(kp.lead_quality)
        .map(([q, n]) => `${esc(QUALITY_LABELS[q] || q)} ${n}`)
        .join(" · ")}</p>

      <h3 class="growth-section-title">השקעה ויחסים</h3>
      <div class="growth-kpis">
        ${tile("הוצאות מדיה", fmtMoney(kp.media_spend_net))}
        ${tile("דמי ניהול", fmtMoney(kp.management_spend_net))}
        ${tile("כלל הוצאות השיווק", fmtMoney(kp.marketing_spend_net), { sub: `שולם ${fmtMoney(kp.marketing_paid_net)}` })}
        ${kv("CPL", kp.cpl, fmtMoney)}
        ${kv("Qualified CPL", kp.qualified_cpl, fmtMoney)}
        ${kv("CAC", kp.cac, fmtMoney)}
        ${kv("עלות לעסקה", kp.cost_per_deal, fmtMoney)}
        ${kv("ROAS לפי עסקאות", kp.roas, (v) => `×${num(v)}`)}
        ${kv("שווי עסקאות להשקעה", kp.value_to_investment, (v) => `×${num(v)}`)}
      </div>

      <h3 class="growth-section-title">גרפים</h3>
      <div class="growth-charts">
        ${lineChart(charts.cumulative, "deal_value_net", "deal_value_target", "שווי עסקאות מצטבר")}
        ${lineChart(charts.cumulative, "collected_net", "collected_target", "גבייה מצטברת")}
        ${weeklyBars(charts.weekly)}
      </div>
      <p class="growth-muted growth-small">המשפך המלא בלשונית "משפך", וניצול התקציב בלשונית "תקציב".</p>
      <h3 class="growth-section-title">ביצועים שבועיים</h3>
      ${weeklyTable(charts.weekly)}`;

    const rerender = () => renderDashboardTab(body);
    body.querySelector("#gk-period").addEventListener("change", (e) => {
      f.period = e.target.value;
      rerender();
    });
    body.querySelector("#gk-from")?.addEventListener("change", (e) => { f.from = e.target.value; rerender(); });
    body.querySelector("#gk-to")?.addEventListener("change", (e) => { f.to = e.target.value; rerender(); });
    [["#gk-source", "source"], ["#gk-campaign", "campaign"], ["#gk-service", "service"]].forEach(([sel, key]) =>
      body.querySelector(sel).addEventListener("change", (e) => {
        f[key] = e.target.value;
        rerender();
      }),
    );
    body.querySelector("#gk-alerts").addEventListener("click", () => openAlertSettings(program));
  }

  async function openAlertSettings(program) {
    const base = `/programs/${encodeURIComponent(program.id)}/alert-settings`;
    const s = await call(base);
    const card = k.openModal(`
      <div class="growth-detail-head"><h3>ספי התראות</h3>
        <button type="button" class="btn btn--ghost btn--small" data-close>סגירה</button></div>
      <form class="growth-form" id="gk-alert-form">
        <p class="growth-muted">ההתראות מופיעות בפעמון, נבדקות פעם בשעה, ואף פעם לא נשלחות ללקוח. תקציב לא משתנה אוטומטית.</p>
        <label class="modal-field-label">ליד חדש בלי מגע, אחרי (שעות)<input name="untreated_lead_hours" type="number" min="1" max="720" value="${esc(s.untreated_lead_hours)}" /></label>
        <label class="modal-field-label">התחייבות שיווק קרובה (ימים מראש)<input name="upcoming_commitment_days" type="number" min="0" max="90" value="${esc(s.upcoming_commitment_days)}" /></label>
        <label class="modal-field-label">פער מהיעד שמפעיל התראה (%)<input name="gap" type="number" min="0" max="99" value="${esc(Math.round(Number(s.target_gap_ratio) * 100))}" /></label>
        <div class="modal-actions"><button type="submit" class="btn btn--primary">שמירה</button></div>
      </form>`);
    card.querySelector("#gk-alert-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const data = new FormData(event.target);
      await put(base, {
        untreated_lead_hours: Number(data.get("untreated_lead_hours")),
        upcoming_commitment_days: Number(data.get("upcoming_commitment_days")),
        target_gap_ratio: (Number(data.get("gap")) / 100).toFixed(2),
      });
      toast("הספים נשמרו");
      k.closeModal();
    });
  }

  // --- weekly review tab ---------------------------------------------------
  async function renderReviewsTab(body) {
    const program = needProgram(body);
    if (!program) return;
    const reviews = await call(`/programs/${encodeURIComponent(program.id)}/reviews`);
    body.innerHTML = `
      <div class="growth-toolbar">
        <label class="growth-check">שבוע של <input type="date" id="gr-week" value="${esc(todayIso())}" /></label>
        <button type="button" class="btn btn--primary" id="gr-new">+ סקירה שבועית</button>
      </div>
      <p class="growth-muted growth-small">סקירה נפתחת ידנית. עד הסגירה המספרים מתעדכנים בכל שמירה; בסגירה הם ננעלים יחד עם גרסת היעדים.</p>
      <div class="growth-leads">${
        reviews.length
          ? reviews
              .map(
                (r) => `<button type="button" class="growth-lead-row growth-review-row" data-review="${esc(r.id)}">
              <span class="growth-lead-main"><strong>${esc(fmtDate(r.week_start))}–${esc(fmtDate(r.week_end))}</strong>
                <span class="growth-muted">עד יום ${r.day_index}</span></span>
              ${r.checkpoint !== "none" ? `<span class="growth-chip growth-chip--warn">יום ${esc(r.checkpoint)}</span>` : "<span></span>"}
              <span class="growth-chip ${r.status === "final" ? "growth-kind--receipt" : ""}">${r.status === "final" ? "נסגרה" : "טיוטה"}</span>
              <span class="growth-lead-meta">${esc(r.decisions.length)} החלטות</span>
            </button>`,
              )
              .join("")
          : `<div class="empty-state">עדיין אין סקירות.</div>`
      }</div>`;
    body.querySelector("#gr-new").addEventListener("click", async () => {
      const review = await post(`/programs/${encodeURIComponent(program.id)}/reviews`, {
        week_of: body.querySelector("#gr-week").value || null,
      });
      toast("הסקירה נפתחה");
      await renderReviewsTab(body);
      openReview(review, body);
    });
    const byId = Object.fromEntries(reviews.map((r) => [r.id, r]));
    body.querySelectorAll("[data-review]").forEach((row) =>
      row.addEventListener("click", () => openReview(byId[row.dataset.review], body)),
    );
  }

  function compareTable(m) {
    const rows = [
      ["לידים", "leads", num],
      ["לידים ממומנים", "leads_paid", num],
      ["רלוונטיים", "relevant_leads", num],
      ["שיחות או פגישות", "conversations", num],
      ["עסקאות שנסגרו", "deals_won", num],
      ["שווי עסקאות", "deal_value_net", fmtMoney],
      ["גבייה", "collected_net", fmtMoney],
      ["הוצאות מדיה", "media_spend_net", fmtMoney],
    ];
    const cell = (snap, key, fmt) => (snap ? esc(fmt(snap[key])) : "—");
    const kpiRow = (label, key, fmt) =>
      `<tr><th scope="row">${esc(label)}</th>${["week", "previous_week", "cumulative"]
        .map((part) => `<td>${m[part] && m[part][key] && m[part][key].value !== undefined ? esc(m[part][key].value == null ? "—" : fmt(m[part][key].value)) : "—"}</td>`)
        .join("")}</tr>`;
    return `<div class="growth-table-wrap"><table class="growth-targets">
      <thead><tr><th></th><th>השבוע</th><th>שבוע קודם</th><th>מצטבר</th></tr></thead>
      <tbody>${rows
        .map(([label, key, fmt]) => `<tr><th scope="row">${esc(label)}</th><td>${cell(m.week, key, fmt)}</td><td>${cell(m.previous_week, key, fmt)}</td><td>${cell(m.cumulative, key, fmt)}</td></tr>`)
        .join("")}${kpiRow("CPL", "cpl", fmtMoney)}${kpiRow("שיעור רלוונטיות", "relevance_rate", pct)}</tbody></table></div>`;
  }

  function decisionRow(d = {}, readOnly) {
    return `<div class="growth-form-row growth-decision" data-decision>
      <input data-field="decision" maxlength="1000" placeholder="החלטה" value="${esc(d.decision || "")}"${readOnly ? " disabled" : ""} />
      <input data-field="owner" maxlength="200" placeholder="אחראי" value="${esc(d.owner || "")}"${readOnly ? " disabled" : ""} />
      <input data-field="due_date" type="date" value="${esc(d.due_date || "")}" aria-label="מועד יעד"${readOnly ? " disabled" : ""} />
      ${readOnly ? "" : `<button type="button" class="btn btn--ghost btn--small" data-remove>הסרה</button>`}
    </div>`;
  }

  function openReview(review, tabBody) {
    const m = review.metrics || {};
    const final = review.status === "final";
    const gaps = m.target_gaps || [];
    const pos = m.position || {};
    const card = k.openModal(
      `
      <div class="growth-detail-head"><h3>סקירה שבועית ${esc(fmtDate(review.week_start))}–${esc(fmtDate(review.week_end))}</h3>
        <button type="button" class="btn btn--ghost btn--small" data-close>סגירה</button></div>
      ${review.checkpoint !== "none" ? `<p class="growth-alert">${esc(CHECKPOINT_LABELS[review.checkpoint] || "")}</p>` : ""}
      <p class="growth-muted growth-small">${final ? `נסגרה ${esc(fmtDate(review.finalized_at))} · ` : ""}גרסת יעדים ${esc(review.targets_version || "—")} · עד יום ${review.day_index} בתוכנית</p>
      ${compareTable(m)}
      <h4 class="growth-section-title">פערי יעד (מצטבר)</h4>
      ${
        gaps.length
          ? `<ul class="growth-gaps">${gaps.map((g) => `<li>${esc(METRIC_LABELS[g.metric] || g.metric)}: ${esc(MONEY_METRICS.has(g.metric) ? fmtMoney(g.actual) : num(g.actual))} מתוך ${esc(MONEY_METRICS.has(g.metric) ? fmtMoney(g.target) : num(g.target))} (${esc(pct(g.ratio))})</li>`).join("")}</ul>`
          : `<p class="growth-muted">אין יעדים לתוכנית.</p>`
      }
      <p class="growth-muted">עסקאות פתוחות: ${esc(pos.open_deals ?? "—")} (${esc(fmtMoney(pos.open_deals_value_net))}) · גבייה צפויה ב-30 יום: ${esc(fmtMoney(pos.expected_collection_net))} · יתרת גבייה: ${esc(fmtMoney(pos.collection_balance_net))}</p>
      <form class="growth-form" id="gr-form">
        <label class="modal-field-label">מסקנות<textarea name="conclusions" rows="3" maxlength="10000"${final ? " disabled" : ""}>${esc(review.conclusions || "")}</textarea></label>
        <div class="modal-field-label">החלטות</div>
        <div id="gr-decisions">${(review.decisions.length ? review.decisions : final ? [] : [{}]).map((d) => decisionRow(d, final)).join("")}</div>
        ${
          final
            ? ""
            : `<button type="button" class="btn btn--ghost btn--small" id="gr-add">+ החלטה</button>
          <div class="modal-actions">
            <button type="button" class="btn btn--ghost" id="gr-finalize">סגירת הסקירה ונעילת המספרים</button>
            <button type="submit" class="btn btn--primary">שמירת טיוטה</button>
          </div>`
        }
      </form>`,
      true,
    );
    if (final) return;
    const list = card.querySelector("#gr-decisions");
    const bindRemove = () =>
      list.querySelectorAll("[data-remove]").forEach((btn) => (btn.onclick = () => btn.closest("[data-decision]").remove()));
    bindRemove();
    card.querySelector("#gr-add").addEventListener("click", () => {
      list.insertAdjacentHTML("beforeend", decisionRow({}, false));
      bindRemove();
    });
    const collect = () => ({
      conclusions: card.querySelector("[name=conclusions]").value,
      decisions: [...list.querySelectorAll("[data-decision]")]
        .map((row) => ({
          decision: row.querySelector('[data-field="decision"]').value.trim(),
          owner: k.nullIfBlank(row.querySelector('[data-field="owner"]').value),
          due_date: row.querySelector('[data-field="due_date"]').value || null,
        }))
        .filter((d) => d.decision),
    });
    card.querySelector("#gr-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const saved = await patch(`/reviews/${review.id}`, collect());
      toast("הטיוטה נשמרה");
      await renderReviewsTab(tabBody);
      openReview(saved, tabBody);
    });
    const finalizeBtn = card.querySelector("#gr-finalize");
    finalizeBtn.addEventListener("click", async () => {
      if (!finalizeBtn.dataset.armed) {
        finalizeBtn.dataset.armed = "1";
        finalizeBtn.textContent = "לחץ שוב לאישור: לאחר הסגירה אין עריכה";
        return;
      }
      await patch(`/reviews/${review.id}`, collect());
      const closed = await post(`/reviews/${review.id}/finalize`);
      toast("הסקירה נסגרה");
      await renderReviewsTab(tabBody);
      openReview(closed, tabBody);
    });
  }

  G.registerTab("overview", "סקירה", renderDashboardTab);
  G.registerTab("reviews", "בקרה שבועית", renderReviewsTab);
})();
