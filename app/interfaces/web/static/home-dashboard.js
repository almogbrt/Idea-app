// Home dashboard widgets: cash flow KPIs and trend, my day, projects from
// Trello and active clients. They render from the data app.js already
// fetches (it dispatches idea:* events after each load), so the home screen
// makes no extra API calls and computes nothing the existing screens don't.
(function () {
  const $ = (id) => document.getElementById(id);
  const grid = $("home-grid");
  if (!grid) return;

  const state = { daily: undefined, forecast: undefined, events: null, conflicts: [], keys: null, board: undefined };
  const HEALTH_ORDER = { red: 0, yellow: 1, green: 2 };
  const HEALTH_LABEL = { red: "באיחור", yellow: "יעד קרוב", green: "בשליטה" };
  const MAX_PROJECTS = 6;
  const MAX_CLIENTS = 8;
  const DUE_SOON_HOURS = 48;

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  function empty(text) {
    return el("p", "home-card-empty", text);
  }

  function goto(page) {
    const nav = document.querySelector(`.nav-item[data-nav="${page}"]`);
    if (nav) nav.click();
  }

  grid.addEventListener("click", (event) => {
    const button = event.target.closest("[data-goto]");
    if (button) goto(button.dataset.goto);
  });

  // ── Zone B: cash flow ────────────────────────────────────────────────
  function kpi(label, value, note, tone) {
    const card = el("div", `home-kpi${tone ? ` home-kpi--${tone}` : ""}`);
    card.append(el("div", "home-kpi-label", label), el("div", "home-kpi-value", value));
    if (note) card.append(el("div", "home-kpi-note", note));
    return card;
  }

  function trendChart(days) {
    const values = days.map((d) => d.closing_balance);
    const W = 640;
    const H = 150;
    const PAD_X = 8;
    const PAD_Y = 14;
    const min = Math.min(0, ...values);
    const max = Math.max(0, ...values);
    const span = max - min || 1;
    // RTL: the first day sits on the right, like the rest of the screen.
    const x = (i) => W - PAD_X - (i * (W - 2 * PAD_X)) / Math.max(1, values.length - 1);
    const y = (v) => PAD_Y + ((max - v) * (H - 2 * PAD_Y)) / span;
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    svg.setAttribute("preserveAspectRatio", "none");
    svg.setAttribute("role", "img");
    const low = Math.min(...values);
    svg.setAttribute(
      "aria-label",
      `יתרה יומית ל־${values.length} ימים, מ־${formatShekel(values[0])} עד ${formatShekel(values[values.length - 1])}, שפל ${formatShekel(low)}`,
    );
    const zero = document.createElementNS(ns, "line");
    zero.setAttribute("x1", PAD_X);
    zero.setAttribute("x2", W - PAD_X);
    zero.setAttribute("y1", y(0));
    zero.setAttribute("y2", y(0));
    zero.setAttribute("class", "home-chart-zero");
    const points = values.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`);
    const area = document.createElementNS(ns, "path");
    area.setAttribute("d", `M${points[0]} L${points.join(" L")} L${x(values.length - 1)},${y(0)} L${x(0)},${y(0)} Z`);
    area.setAttribute("class", "home-chart-area");
    const line = document.createElementNS(ns, "polyline");
    line.setAttribute("points", points.join(" "));
    line.setAttribute("class", "home-chart-line");
    svg.append(area, zero, line);
    values.forEach((v, i) => {
      if (v >= 0 && i !== 0) return;
      const dot = document.createElementNS(ns, "circle");
      dot.setAttribute("cx", x(i));
      dot.setAttribute("cy", y(v));
      dot.setAttribute("r", 4);
      dot.setAttribute("class", v < 0 ? "home-chart-dot home-chart-dot--neg" : "home-chart-dot");
      svg.append(dot);
    });
    const wrap = el("div", "home-chart-wrap");
    const axis = el("div", "home-chart-axis");
    axis.append(el("span", "", `היום · ${formatDayLabel(days[0].day)}`), el("span", "", formatDayLabel(days[days.length - 1].day)));
    const legend = el("div", "home-chart-legend", "יתרה בסוף כל יום · הקו המקווקו הוא אפס");
    wrap.append(svg, axis, legend);
    return wrap;
  }

  function renderFinance() {
    const { daily, forecast } = state;
    if (daily === undefined && forecast === undefined) return;
    const kpis = [];
    if (daily) {
      kpis.push(
        kpi(
          "יתרה בתחילת היום",
          formatShekel(daily.opening_balance),
          daily.balance_entered ? "לפי יתרת הבנק + תנועות מאז" : "לא הוזנה יתרת בנק",
          daily.opening_balance < 0 ? "danger" : "",
        ),
        kpi(
          "הכנסות צפויות · 14 יום",
          formatShekel(daily.expected_income),
          daily.overdue.length ? `כולל ${formatShekel(daily.overdue_total)} באיחור` : "לפי מעקב הכנסות",
          "good",
        ),
      );
    }
    if (forecast) {
      const month = forecast.current;
      kpis.push(
        kpi(
          "יתרה צפויה בסוף החודש",
          formatShekel(month.projected_balance),
          `תחזית ${month.month}`,
          month.projected_balance < 0 ? "danger" : "",
        ),
      );
    }
    if (daily) {
      kpis.push(
        kpi(
          "נקודת שפל",
          formatShekel(daily.lowest_balance),
          daily.lowest_balance_day ? formatDayLabel(daily.lowest_balance_day) : "",
          daily.lowest_balance < 0 ? "danger" : "",
        ),
      );
    }
    if (forecast) {
      kpis.push(kpi("הכנסה נדרשת לאיזון", formatShekel(forecast.current.breakeven_income), `החודש · ${forecast.current.month}`));
    }
    $("home-finance-kpis").replaceChildren(...kpis);
    $("home-finance-chart").replaceChildren(daily && daily.days.length > 1 ? trendChart(daily.days) : "");
    const source = daily || (forecast && forecast.forecast);
    if (source) {
      const time = new Date(source.fetched_at).toLocaleTimeString("he-IL", { hour: "2-digit", minute: "2-digit" });
      $("home-finance-updated").textContent = source.stale ? `נתונים מ־${time} · הגיליון לא זמין כרגע` : `עודכן ${time}`;
    }
    const message = $("home-finance-message");
    message.hidden = kpis.length > 0;
    if (!kpis.length) message.textContent = "גיליון התזרים לא מוגדר או לא זמין כרגע.";
  }

  document.addEventListener("idea:daily", (e) => {
    state.daily = e.detail;
    renderFinance();
  });
  document.addEventListener("idea:forecast", (e) => {
    state.forecast = e.detail;
    renderFinance();
  });

  // ── Zone C: my day ───────────────────────────────────────────────────
  function sameLocalDay(iso, today) {
    if (!iso.includes("T")) return iso === localIsoDate(today);
    return localIsoDate(new Date(iso)) === localIsoDate(today);
  }

  function trelloCards(board) {
    if (!board) return [];
    return board.lists.flatMap((list) => list.cards.map((card) => ({ card, list: list.name })));
  }

  function dueBadge(card) {
    const overdue = !card.due_complete && new Date(card.due) < new Date();
    return el("span", `trello-due${card.due_complete ? " trello-due--done" : overdue ? " trello-due--overdue" : ""}`, formatTrelloDue(card.due));
  }

  function cardLink(card, className) {
    const link = el("a", className, card.name);
    link.href = card.url;
    link.target = "_blank";
    link.rel = "noopener";
    return link;
  }

  function renderDay() {
    const body = $("home-day-body");
    if (state.events === null && state.board === undefined) return;
    const now = new Date();
    const blocks = [];

    if (state.events !== null) {
      const today = state.events
        .filter((e) => sameLocalDay(e.start, now))
        .filter((e) => !e.end || !e.end.includes("T") || new Date(e.end) > now);
      const group = el("div", "home-day-group");
      group.append(el("h3", "home-day-title", today.length ? `פגישות היום (${today.length})` : "פגישות היום"));
      if (!today.length) group.append(empty("אין עוד פגישות היום."));
      const conflicted = new Set(state.conflicts.flat().map((e) => e.id));
      for (const event of today) {
        const row = el("div", `home-day-row${conflicted.has(event.id) ? " home-day-row--conflict" : ""}`);
        const time = event.start.includes("T") ? formatEventTime(event.start, event.end) : "כל היום";
        const project = state.keys ? classifyEvent(event, state.keys) : "";
        row.append(el("span", "home-day-time", time), el("span", "home-day-text", event.summary));
        if (project) row.append(el("span", `calendar-item-tag calendar-item-tag--${project === "IDEA" ? "idea" : "personal"}`, project));
        group.append(row);
      }
      if (state.conflicts.length) {
        group.append(el("div", "home-day-alert", `${state.conflicts.length} התנגשויות ביומן ב־7 הימים הקרובים`));
      }
      blocks.push(group);
    }

    if (state.board) {
      const soon = now.getTime() + DUE_SOON_HOURS * 3600000;
      const due = trelloCards(state.board)
        .filter(({ card }) => card.due && !card.due_complete && new Date(card.due).getTime() <= soon)
        .sort((a, b) => new Date(a.card.due) - new Date(b.card.due));
      const overdue = due.filter(({ card }) => new Date(card.due) < now).length;
      const group = el("div", "home-day-group");
      group.append(
        el("h3", "home-day-title", overdue ? `משימות דחופות · ${overdue} באיחור` : "משימות דחופות"),
      );
      if (!due.length) group.append(empty("אין משימות באיחור או ב־48 השעות הקרובות."));
      for (const { card, list } of due.slice(0, 6)) {
        const row = el("div", "home-day-row");
        const text = el("span", "home-day-text");
        text.append(cardLink(card, "home-link"), el("span", "home-day-sub", list));
        row.append(dueBadge(card), text);
        group.append(row);
      }
      if (due.length > 6) group.append(el("div", "home-day-more", `ועוד ${due.length - 6}`));
      blocks.push(group);
    }
    body.replaceChildren(...blocks);
  }

  document.addEventListener("idea:calendar", (e) => {
    state.events = e.detail.events;
    state.conflicts = e.detail.conflicts;
    state.keys = e.detail.keys;
    renderDay();
  });

  // ── Zone F: projects and tasks from Trello ───────────────────────────
  function progress(card) {
    const items = card.checklists.flatMap((c) => c.items);
    return { done: items.filter((i) => i.complete).length, total: items.length };
  }

  function renderProjects() {
    const body = $("home-projects-body");
    const boardLink = $("home-projects-board");
    const board = state.board;
    if (!board) {
      boardLink.hidden = true;
      body.replaceChildren(empty("טרלו לא מחובר או לא זמין כרגע."));
      return;
    }
    boardLink.href = board.url;
    boardLink.hidden = !board.url;
    const projects = trelloCards(board)
      .map((entry) => ({ ...entry, ...progress(entry.card) }))
      .filter((p) => p.total > 0 && p.done < p.total)
      .sort((a, b) => {
        const da = a.card.due ? new Date(a.card.due).getTime() : Infinity;
        const db = b.card.due ? new Date(b.card.due).getTime() : Infinity;
        return da - db || a.done / a.total - b.done / b.total;
      });
    if (!projects.length) {
      body.replaceChildren(empty("אין כרטיסים עם צ׳קליסט פתוח בלוח."));
      return;
    }
    const rows = projects.slice(0, MAX_PROJECTS).map(({ card, list, done, total }) => {
      const row = el("div", "home-project");
      const head = el("div", "home-project-head");
      head.append(cardLink(card, "home-link home-project-name"));
      if (card.due) head.append(dueBadge(card));
      const meter = el("div", "home-meter");
      meter.setAttribute("role", "progressbar");
      meter.setAttribute("aria-valuemin", "0");
      meter.setAttribute("aria-valuemax", String(total));
      meter.setAttribute("aria-valuenow", String(done));
      meter.setAttribute("aria-label", `${card.name}: ${done} מתוך ${total}`);
      const fill = el("span");
      fill.style.width = `${Math.round((done / total) * 100)}%`;
      meter.append(fill);
      const meta = el("div", "home-project-meta");
      meta.append(el("span", "", list), el("span", "", `${done}/${total} סעיפים`));
      row.append(head, meter, meta);
      return row;
    });
    if (projects.length > MAX_PROJECTS) rows.push(el("div", "home-day-more", `ועוד ${projects.length - MAX_PROJECTS} בלוח`));
    body.replaceChildren(...rows);
  }

  document.addEventListener("idea:trello", (e) => {
    state.board = e.detail;
    renderProjects();
    renderDay();
  });

  // ── Zone D: active clients ───────────────────────────────────────────
  document.addEventListener("idea:clients", (e) => {
    const { clients, tasks, projects } = e.detail;
    const body = $("home-clients-body");
    if (!clients.length) {
      body.replaceChildren(empty("עדיין אין לקוחות."));
      return;
    }
    const ranked = clients.map((c) => {
      const projectIds = new Set(projects.filter((p) => p.client_id === c.id).map((p) => p.id));
      const own = tasks.filter((t) => t.client_id === c.id || projectIds.has(t.project_id));
      return { client: c, health: clientHealthStatus(own), open: own.filter((t) => t.status !== "done").length };
    });
    ranked.sort((a, b) => HEALTH_ORDER[a.health] - HEALTH_ORDER[b.health] || b.open - a.open);
    const cards = ranked.slice(0, MAX_CLIENTS).map(({ client, health, open }) => {
      const card = el("button", "home-client");
      card.type = "button";
      card.innerHTML = clientAvatarHtml(client, "home-client-logo");
      const text = el("span", "home-client-text");
      text.append(el("span", "home-client-name", client.name), el("span", "home-client-sub", open ? `${open} משימות פתוחות` : "אין משימות פתוחות"));
      const status = el("span", `home-client-status home-client-status--${health}`, HEALTH_LABEL[health]);
      card.append(text, status);
      card.addEventListener("click", () => openClientModal(client.id));
      return card;
    });
    body.replaceChildren(...cards);
  });
})();

// Finance screen: projected month-end balance per month from the same
// forecast the table shows. Months before the current one are history from
// the sheet; the current one and later are forecast.
(function () {
  const box = document.getElementById("finance-months-chart");
  if (!box) return;
  const H = 180;

  document.addEventListener("idea:forecast", (e) => {
    if (!e.detail) {
      box.replaceChildren();
      return;
    }
    const { forecast, current } = e.detail;
    const months = forecast.months.filter((m) => m.projected_balance !== null);
    if (months.length < 2) {
      box.replaceChildren();
      return;
    }
    const currentKey = monthSortKey(current.month);
    const values = months.map((m) => m.projected_balance);
    const top = Math.max(0, ...values);
    const bottom = Math.min(0, ...values);
    const span = top - bottom || 1;
    const zeroY = (top / span) * H;

    const bars = document.createElement("div");
    bars.className = "finance-chart-bars";
    bars.style.setProperty("--chart-h", `${H}px`);
    const zero = document.createElement("div");
    zero.className = "finance-chart-zero";
    zero.style.top = `${zeroY}px`;
    bars.append(zero);

    for (const m of months) {
      const key = monthSortKey(m.month);
      const kind = key < currentKey ? "past" : key === currentKey ? "current" : "future";
      const v = m.projected_balance;
      const col = document.createElement("div");
      col.className = `finance-chart-col finance-chart-col--${kind}`;
      const label = `${m.month}: ${formatShekel(v)}${kind === "past" ? " (עבר)" : kind === "current" ? " (החודש)" : " (תחזית)"}`;
      col.title = label;
      const track = document.createElement("div");
      track.className = "finance-chart-track";
      const bar = document.createElement("span");
      bar.className = `finance-chart-bar${v < 0 ? " finance-chart-bar--neg" : ""}`;
      const h = Math.max(2, (Math.abs(v) / span) * H);
      bar.style.height = `${h}px`;
      bar.style.top = `${v >= 0 ? zeroY - h : zeroY}px`;
      track.append(bar);
      const name = document.createElement("div");
      name.className = "finance-chart-label";
      name.textContent = m.month.slice(0, 2) + "/" + m.month.slice(-2);
      col.append(track, name);
      bars.append(col);
    }

    const lowest = months.reduce((a, b) => (b.projected_balance < a.projected_balance ? b : a));
    const chart = document.createElement("figure");
    chart.className = "finance-chart-figure";
    chart.setAttribute("role", "img");
    chart.setAttribute(
      "aria-label",
      `יתרה צפויה בסוף כל חודש, ${months.length} חודשים. הנמוכה: ${lowest.month}, ${formatShekel(lowest.projected_balance)}`,
    );
    const legend = document.createElement("figcaption");
    legend.className = "finance-chart-legend";
    legend.innerHTML =
      '<span class="finance-key finance-key--past">חודשים שעברו (מהגיליון)</span>' +
      '<span class="finance-key finance-key--current">החודש</span>' +
      '<span class="finance-key finance-key--future">תחזית</span>' +
      '<span class="finance-key finance-key--neg">מתחת לאפס</span>';
    chart.append(bars, legend);
    box.replaceChildren(chart);
  });
})();

// Client file tabs: details / tasks and meetings / documents. Every field
// and control stays where app.js expects it; the tabs only show one group
// at a time, and the file opens on details each time.
(function () {
  const modal = document.getElementById("client-modal");
  if (!modal) return;
  const tabs = [...modal.querySelectorAll(".client-tab")];

  function select(name, focus) {
    for (const tab of tabs) {
      const on = tab.dataset.clientTab === name;
      tab.setAttribute("aria-selected", String(on));
      tab.tabIndex = on ? 0 : -1;
      document.getElementById(tab.getAttribute("aria-controls")).hidden = !on;
      if (on && focus) tab.focus();
    }
  }

  tabs.forEach((tab, i) => {
    tab.addEventListener("click", () => select(tab.dataset.clientTab));
    tab.addEventListener("keydown", (e) => {
      // RTL: the next tab is to the left.
      const step = { ArrowLeft: 1, ArrowRight: -1, Home: -i, End: tabs.length - 1 - i }[e.key];
      if (step === undefined) return;
      e.preventDefault();
      select(tabs[(i + step + tabs.length) % tabs.length].dataset.clientTab, true);
    });
  });

  new MutationObserver(() => {
    if (!modal.hidden) select("details");
  }).observe(modal, { attributes: true, attributeFilter: ["hidden"] });
})();
