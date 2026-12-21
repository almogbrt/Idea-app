// Client file 360: the overview and money tabs of the client modal.
//
// Reads only data the system already has. Nothing here is stored twice:
//   - client, notes and projects come with the `client-open` event that
//     app.js fires from openClientModal (GET /clients/{id});
//   - open tasks come from the client's linked Trello card or list (the same
//     board app.js already caches);
//   - meetings are the Google Calendar events the client's email is invited
//     to (GET /calendar/events/with-attendee), 6 months back to 3 ahead;
//   - deals, collected and open balance come from GROWTH
//     (GET /growth/deals?client_id=...). Editing stays in GROWTH: a deal row
//     opens the deal there.
// When GROWTH is off (no window.GrowthModule) the money parts are left out.
(function () {
  const modal = document.getElementById("client-modal");
  const overview = document.getElementById("client-panel-overview");
  if (!modal || !overview) return;
  const moneyPanel = document.getElementById("client-panel-money");
  const meetingsBody = document.getElementById("client-meetings-body");

  const DEAL_STATUS_LABELS = { open: "פתוחה", won: "נסגרה", lost: "אבדה", cancelled: "בוטלה" };
  const ils = new Intl.NumberFormat("he-IL", {
    style: "currency",
    currency: "ILS",
    maximumFractionDigits: 0,
  });
  const fmtMoney = (v) => ils.format(Number(v) || 0);
  const fmtDate = (iso) => (iso ? new Date(iso).toLocaleDateString("he-IL") : "");
  // All-day events come as a bare date; timed ones also show the hour.
  const fmtWhen = (iso) => {
    if (!iso) return "";
    const d = new Date(iso);
    const day = d.toLocaleDateString("he-IL", { weekday: "short", day: "numeric", month: "numeric", year: "numeric" });
    return iso.length <= 10 ? day : `${day} · ${d.toLocaleTimeString("he-IL", { hour: "2-digit", minute: "2-digit" })}`;
  };
  const DAY_MS = 24 * 60 * 60 * 1000;
  const esc = (v) => escapeHtml(v == null ? "" : String(v));

  // Ignores late answers from a client file that is no longer open.
  let openSeq = 0;

  function growth() {
    return moneyPanel ? window.GrowthModule : null;
  }

  // --- data ----------------------------------------------------------------
  async function loadBoard() {
    if (typeof trelloBoardCache !== "undefined" && trelloBoardCache) return trelloBoardCache;
    try {
      return await apiFetch("/trello/board");
    } catch {
      return null;
    }
  }

  // Open tasks of the client's Trello card (unchecked checklist items) or
  // list (cards not marked done), soonest due date first.
  function openTrelloTasks(board, ref) {
    const found = findTrelloRef(board, ref);
    if (!found) return null;
    if (found.kind === "card") {
      const due = found.card.due_complete ? null : found.card.due;
      return found.card.checklists.flatMap((c) =>
        c.items.filter((i) => !i.complete).map((i) => ({ name: i.name, due, url: found.card.url })),
      );
    }
    return found.list.cards
      .filter((c) => !c.due_complete)
      .map((c) => ({ name: c.name, due: c.due, url: c.url }))
      .sort((a, b) => (a.due || "9999").localeCompare(b.due || "9999"));
  }

  // null = the client has no email, so meetings can't be matched.
  async function loadMeetings(email) {
    if (!email) return null;
    const now = Date.now();
    const params = new URLSearchParams({
      email,
      time_min: new Date(now - 182 * DAY_MS).toISOString(),
      time_max: new Date(now + 92 * DAY_MS).toISOString(),
    });
    return apiFetch(`/calendar/events/with-attendee?${params}`);
  }

  function splitMeetings(events) {
    // Google returns local offsets (+02:00), so compare times, not strings.
    const now = Date.now();
    const ended = (e) => new Date(e.end || e.start).getTime() < now;
    const upcoming = events.filter((e) => !ended(e));
    const past = events.filter(ended).reverse();
    return { upcoming, past };
  }

  function meetingItem(e) {
    const title = e.html_link
      ? `<a href="${esc(e.html_link)}" target="_blank" rel="noopener">${esc(e.summary)}</a>`
      : esc(e.summary);
    return `<li>${title}<span class="cf-muted"> · ${esc(fmtWhen(e.start))}</span></li>`;
  }

  async function loadDeals(clientId) {
    const page = await apiFetch(`/growth/deals?client_id=${encodeURIComponent(clientId)}&limit=100`);
    return page.items;
  }

  // Net sums plus their gross (with each deal's own VAT rate), since the
  // client pays the gross amount.
  function dealSums(items) {
    const sums = { won: 0, collected: 0, balance: 0, wonGross: 0, collectedGross: 0, balanceGross: 0, openCount: 0, openValue: 0, openValueGross: 0, openBalance: 0 };
    for (const { deal, totals } of items) {
      const vat = 1 + Number(deal.vat_rate || 0);
      if (deal.status === "won") {
        sums.won += Number(totals.value_net);
        sums.collected += Number(totals.collected_net);
        sums.balance += Number(totals.balance_net);
        sums.wonGross += Number(totals.value_net) * vat;
        sums.collectedGross += Number(totals.collected_net) * vat;
        sums.balanceGross += Number(totals.balance_net) * vat;
      } else if (deal.status === "open") {
        // An open deal's unpaid part counts as balance to collect too.
        sums.openCount += 1;
        sums.openValue += Number(totals.value_net);
        sums.openValueGross += Number(totals.value_net) * vat;
        sums.openBalance += Number(totals.balance_net);
        sums.collected += Number(totals.collected_net);
        sums.collectedGross += Number(totals.collected_net) * vat;
        sums.balance += Number(totals.balance_net);
        sums.balanceGross += Number(totals.balance_net) * vat;
      }
    }
    return sums;
  }

  // --- rendering -------------------------------------------------------------
  function kpi(label, value, ...notes) {
    return `<div class="cf-kpi"><span class="cf-kpi-label">${esc(label)}</span><strong class="cf-kpi-value">${esc(value)}</strong>${notes
      .filter(Boolean)
      .map((n) => `<span class="cf-kpi-note">${esc(n)}</span>`)
      .join("")}</div>`;
  }

  function section(title, body, action) {
    return `<section class="cf-section"><div class="cf-section-head"><h4>${esc(title)}</h4>${action || ""}</div>${body}</section>`;
  }

  function empty(text) {
    return `<p class="client-modal-list-empty">${esc(text)}</p>`;
  }

  function renderOverview(detail, tasks, deals, meetings) {
    const { client, projects } = detail;
    const kpis = [];
    if (deals) {
      const s = dealSums(deals);
      kpis.push(
        kpi("עסקאות שנסגרו", fmtMoney(s.won), `${fmtMoney(s.wonGross)} כולל מע״מ`, s.openCount
          ? `${s.openCount === 1 ? "ועוד עסקה פתוחה" : `ועוד ${s.openCount} עסקאות פתוחות`} (${fmtMoney(s.openValue)})`
          : ""),
        kpi("נגבה", fmtMoney(s.collected), `${fmtMoney(s.collectedGross)} כולל מע״מ`),
        kpi(
          "יתרה לגבייה",
          fmtMoney(s.balance),
          `${fmtMoney(s.balanceGross)} כולל מע״מ`,
          s.openBalance ? `מתוכם ${fmtMoney(s.openBalance)} מעסקאות פתוחות` : "",
        ),
      );
    }
    kpis.push(kpi("משימות פתוחות", tasks ? String(tasks.length) : "—", tasks ? "" : "לא מחובר לטרלו"));

    const projectsHtml = projects.length
      ? `<ul class="cf-list">${projects
          .map(
            (p) =>
              `<li><span class="cf-chip">${esc(PROJECT_TYPE_LABELS[p.type] || p.type)}</span> ${esc(p.name)}${
                p.last_task_title ? `<span class="cf-muted"> · ${esc(p.last_task_title)}</span>` : ""
              }</li>`,
          )
          .join("")}</ul>`
      : empty("אין פרויקטים משויכים ללקוח.");

    let tasksHtml;
    if (!tasks) tasksHtml = empty("הלקוח עוד לא מחובר לכרטיס בטרלו. אפשר לחבר בלשונית משימות.");
    else if (!tasks.length) tasksHtml = empty("אין משימות פתוחות.");
    else
      tasksHtml = `<ul class="cf-list">${tasks
        .slice(0, 3)
        .map(
          (t) =>
            `<li><a href="${esc(t.url)}" target="_blank" rel="noopener">${esc(t.name)}</a>${
              t.due ? `<span class="cf-muted"> · עד ${esc(fmtDate(t.due))}</span>` : ""
            }</li>`,
        )
        .join("")}</ul>`;
    const allTasks =
      tasks && tasks.length > 3
        ? `<button type="button" class="home-card-link" data-cf-tab="tasks">לכל ${tasks.length} המשימות</button>`
        : "";

    let nextHtml;
    if (meetings === null) nextHtml = empty("כדי לראות פגישות, צריך מייל ללקוח בלשונית פרטים.");
    else if (meetings === undefined) nextHtml = empty("לא הצלחתי לטעון את היומן כרגע.");
    else {
      const { upcoming, past } = splitMeetings(meetings);
      nextHtml = upcoming.length
        ? `<ul class="cf-list">${meetingItem(upcoming[0])}</ul>`
        : empty(past.length ? `אין פגישה קבועה. הפגישה האחרונה: ${fmtDate(past[0].start)}.` : "אין פגישות ביומן עם הלקוח.");
    }

    const notesHtml = client.notes
      ? `<p class="cf-notes">${esc(client.notes)}</p>`
      : empty("אין פתקים. אפשר להוסיף בלשונית פרטים.");

    overview.innerHTML = `
      <div class="cf-kpis">${kpis.join("")}</div>
      ${section("הפגישה הבאה", nextHtml)}
      ${section("המשימות הקרובות", tasksHtml, allTasks)}
      ${section("פרויקטים", projectsHtml)}
      ${section("פתקים", notesHtml)}
    `;
  }

  function renderMeetings(meetings) {
    if (!meetingsBody) return;
    if (meetings === null) {
      meetingsBody.innerHTML = empty(
        "ללקוח אין מייל. אחרי שתוסיף אותו בלשונית פרטים, יופיעו כאן הפגישות ביומן שהלקוח מוזמן אליהן.",
      );
      return;
    }
    if (meetings === undefined) {
      meetingsBody.innerHTML = empty("לא הצלחתי לטעון את היומן כרגע.");
      return;
    }
    const { upcoming, past } = splitMeetings(meetings);
    const list = (items, none) => (items.length ? `<ul class="cf-list">${items.map(meetingItem).join("")}</ul>` : empty(none));
    meetingsBody.innerHTML = `
      ${section("הבאות", list(upcoming, "אין פגישות קרובות."))}
      ${section("קודמות", list(past.slice(0, 10), "אין פגישות בחצי השנה האחרונה."))}
      <p class="cf-muted cf-small">מוצגות פגישות ביומן שהמייל של הלקוח מוזמן אליהן. פגישה שהלקוח לא הוזמן אליה לא תופיע כאן.</p>`;
  }

  function renderMoney(clientId, deals) {
    if (!moneyPanel) return;
    const G = growth();
    const add =
      G && G.newDealForClient
        ? `<button type="button" class="btn btn--ghost btn--small" data-cf-new-deal>+ עסקה חדשה</button>`
        : "";
    if (!deals) {
      moneyPanel.innerHTML = section("עסקאות", empty("לא הצלחתי לטעון את העסקאות כרגע."), add);
    } else if (!deals.length) {
      moneyPanel.innerHTML = section("עסקאות", empty("עדיין אין עסקאות ללקוח הזה."), add);
    } else {
      const s = dealSums(deals);
      // Net on top, incl-VAT (the deal's own rate) under it.
      const cell = (net, vatRate) =>
        `<td>${esc(fmtMoney(net))}<small class="cf-gross">${esc(fmtMoney(Number(net) * (1 + Number(vatRate || 0))))} כולל מע״מ</small></td>`;
      const rows = deals
        .map(
          ({ deal, totals }) => `
          <tr data-cf-deal="${esc(deal.id)}" tabindex="0">
            <td>${esc(deal.title)}</td>
            <td><span class="cf-chip cf-deal--${esc(deal.status)}">${esc(DEAL_STATUS_LABELS[deal.status] || deal.status)}</span></td>
            ${cell(totals.value_net, deal.vat_rate)}
            ${cell(totals.collected_net, deal.vat_rate)}
            ${deal.status === "won" || deal.status === "open" ? cell(totals.balance_net, deal.vat_rate) : `<td class="cf-muted">—</td>`}
          </tr>`,
        )
        .join("");
      moneyPanel.innerHTML = `
        <div class="cf-kpis">
          ${kpi("עסקאות שנסגרו", fmtMoney(s.won), `${fmtMoney(s.wonGross)} כולל מע״מ`)}
          ${kpi("נגבה", fmtMoney(s.collected), `${fmtMoney(s.collectedGross)} כולל מע״מ`)}
          ${kpi(
            "יתרה לגבייה",
            fmtMoney(s.balance),
            `${fmtMoney(s.balanceGross)} כולל מע״מ`,
            s.openBalance ? `מתוכם ${fmtMoney(s.openBalance)} מעסקאות פתוחות` : "",
          )}
        </div>
        ${section(
          "עסקאות",
          `<div class="cf-table-wrap"><table class="cf-table">
            <thead><tr><th>עסקה</th><th>סטטוס</th><th>שווי</th><th>נגבה</th><th>יתרה</th></tr></thead>
            <tbody>${rows}</tbody>
          </table></div>
          <p class="cf-muted cf-small">היתרה לגבייה כוללת עסקאות שנסגרו ועסקאות פתוחות. לחיצה על עסקה פותחת אותה ב-GROWTH, שם רושמים תשלומים.</p>`,
          add,
        )}`;
    }
    moneyPanel.querySelectorAll("[data-cf-deal]").forEach((row) => {
      const open = () => {
        modal.hidden = true;
        growth().openDeal(row.dataset.cfDeal);
      };
      row.addEventListener("click", open);
      row.addEventListener("keydown", (e) => {
        if (e.key === "Enter") open();
      });
    });
    const addBtn = moneyPanel.querySelector("[data-cf-new-deal]");
    if (addBtn)
      addBtn.addEventListener("click", () => {
        modal.hidden = true;
        growth().newDealForClient(clientId);
      });
  }

  overview.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-cf-tab]");
    if (btn) modal.dispatchEvent(new CustomEvent("client-tab", { detail: btn.dataset.cfTab }));
  });

  modal.addEventListener("client-open", async (e) => {
    const detail = e.detail;
    const seq = ++openSeq;
    overview.innerHTML = empty("טוען…");
    if (moneyPanel) moneyPanel.innerHTML = empty("טוען…");
    if (meetingsBody) meetingsBody.innerHTML = empty("טוען…");

    const [board, deals, meetings] = await Promise.all([
      detail.client.trello_ref ? loadBoard() : Promise.resolve(null),
      growth() ? loadDeals(detail.client.id).catch(() => null) : Promise.resolve(null),
      // undefined = the calendar failed; null = no email to match on.
      loadMeetings(detail.client.email).catch(() => undefined),
    ]);
    if (seq !== openSeq) return;
    const tasks = board ? openTrelloTasks(board, detail.client.trello_ref) : null;
    renderOverview(detail, tasks, deals, meetings);
    renderMeetings(meetings);
    renderMoney(detail.client.id, deals);
  });
})();
