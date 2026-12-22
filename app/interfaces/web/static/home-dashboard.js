// Home dashboard widgets: cash flow KPIs and trend, my day, projects from
// Trello and active clients. They render from the data app.js already
// fetches (it dispatches idea:* events after each load), so the home screen
// makes no extra API calls and computes nothing the existing screens don't.
(function () {
  const $ = (id) => document.getElementById(id);
  const grid = $("home-grid");
  if (!grid) return;

  const state = { daily: undefined, forecast: undefined, events: null, conflicts: [], keys: null, board: undefined, myDay: undefined };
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

  // Delegate from the whole dashboard: some home buttons (e.g. the cash
  // panel's "to finance" link) live in #home-hero, outside the grid.
  ($("dashboard-view") || grid).addEventListener("click", (event) => {
    const button = event.target.closest("[data-goto]");
    if (button) goto(button.dataset.goto);
  });

  // ── Zone B: cash flow ────────────────────────────────────────────────
  const KPI_ICONS = {
    balance: '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6"/><path d="M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/>',
    income: '<rect x="3" y="4" width="18" height="17" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
    month: '<path d="M5 21V4"/><path d="M5 4h12l-2 4 2 4H5"/>',
    low: '<path d="M3 7l6 6 4-4 8 8"/><path d="M21 11v6h-6"/>',
    breakeven: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3"/>',
  };

  function kpi(label, value, note, tone, icon) {
    const card = el("div", `home-kpi${tone ? ` home-kpi--${tone}` : ""}`);
    const head = el("div", "home-kpi-label");
    if (icon) {
      head.insertAdjacentHTML("afterbegin", `<svg class="home-kpi-icon" viewBox="0 0 24 24" aria-hidden="true">${KPI_ICONS[icon]}</svg>`);
    }
    head.append(label);
    card.append(head, el("div", "home-kpi-value", value));
    if (note) card.append(el("div", "home-kpi-note", note));
    return card;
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
          "balance",
        ),
        kpi(
          "הכנסות צפויות · 14 יום",
          formatShekel(daily.expected_income),
          daily.overdue.length ? `כולל ${formatShekel(daily.overdue_total)} באיחור` : "לפי מעקב הכנסות",
          "good",
          "income",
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
          "month",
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
          "low",
        ),
      );
    }
    if (forecast) {
      kpis.push(kpi("הכנסה נדרשת לאיזון", formatShekel(forecast.current.breakeven_income), `החודש · ${forecast.current.month}`, "", "breakeven"));
    }
    $("home-finance-kpis").replaceChildren(...kpis);
    const source = daily || (forecast && forecast.forecast);
    if (source) {
      const time = new Date(source.fetched_at).toLocaleTimeString("he-IL", { hour: "2-digit", minute: "2-digit" });
      $("home-finance-updated").textContent = source.stale ? `נתונים מ־${time} · הגיליון לא זמין כרגע` : `עודכן ${time}`;
    }
    const message = $("home-finance-message");
    message.hidden = kpis.length > 0;
    if (!kpis.length) message.textContent = "גיליון התזרים לא מוגדר או לא זמין כרגע.";
  }

  async function homeTaskRequest(task, method) {     const headers = { "Content-Type": "application/json" };     const token = sessionStorage.getItem("idea_api_token");     if (token) headers["X-Idea-Api-Token"] = token;     const path = method === "DELETE" ? `/api/v1/tasks/${encodeURIComponent(task.id)}` : `/api/v1/tasks/${encodeURIComponent(task.id)}/status`;     const response = await fetch(path, {       method,       headers,       body: method === "DELETE" ? undefined : JSON.stringify({ status: "done" }),     });     if (!response.ok) throw new Error("home task request failed");   }    function setHomeTaskButtonsDisabled(buttons, disabled) {     buttons.forEach((button) => { button.disabled = disabled; });   }    async function completeHomeTask(task, buttons) {     setHomeTaskButtonsDisabled(buttons, true);     try {       await homeTaskRequest(task, "PATCH");       task.status = "done";       renderTodayTasks();     } catch (error) {       setHomeTaskButtonsDisabled(buttons, false);       window.alert("לא הצלחנו לסמן את המשימה כבוצעה. נסו שוב.");     }   }    async function deleteHomeTask(task, buttons) {     if (!window.confirm(`למחוק את המשימה "${task.title || "משימה ללא שם"}"?`)) return;     setHomeTaskButtonsDisabled(buttons, true);     try {       await homeTaskRequest(task, "DELETE");       if (state.myDay) {         state.myDay.tasks = (state.myDay.tasks || []).filter((item) => item.id !== task.id);         const plan = state.myDay.plan || {};         ["main_task_id", "secondary_task_id_1", "secondary_task_id_2"].forEach((key) => {           if (plan[key] === task.id) plan[key] = null;         });       }       renderTodayTasks();     } catch (error) {       setHomeTaskButtonsDisabled(buttons, false);       window.alert("לא הצלחנו למחוק את המשימה. נסו שוב.");     }   }    function renderTodayTasks() {
    const body = document.getElementById("home-today-tasks-body");
    if (!body || state.myDay === undefined) return;
    const plan = (state.myDay && state.myDay.plan) || {};
    const tasks = (state.myDay && state.myDay.tasks) || [];
    const byId = new Map(tasks.map((task) => [task.id, task]));
    const picks = [{ id: plan.main_task_id, label: "מרכזית" }]
      .concat([plan.secondary_task_id_1, plan.secondary_task_id_2].filter(Boolean).map((id) => ({ id, label: "נוספת" })))
      .filter((pick) => { const task = pick.id && byId.get(pick.id); return task && task.status !== "done"; });
    body.replaceChildren();
    tasks.forEach((task) => { if (task && task.status !== "done" && !task.start_at && !task.due_at && !picks.some((pick) => pick.id === task.id)) picks.push({ id: task.id, label: "מהירה" }); }); const jerusalemDay = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Jerusalem", year: "numeric", month: "2-digit", day: "2-digit" }); const todayKey = jerusalemDay.format(new Date()); tasks.filter((task) => task && task.status !== "done" && task.due_at && !picks.some((pick) => pick.id === task.id)).map((task) => { const rawDue = String(task.due_at).trim(); const due = /^\d{4}-\d{2}-\d{2}$/.test(rawDue) ? null : new Date(rawDue); return { task, dueKey: due === null ? rawDue : (Number.isNaN(due.getTime()) ? "" : jerusalemDay.format(due)) }; }).filter(({ dueKey }) => dueKey && dueKey <= todayKey).sort((a, b) => a.dueKey.localeCompare(b.dueKey)).forEach(({ task, dueKey }) => { if (!picks.some((pick) => pick.id === task.id)) picks.push({ id: task.id, label: dueKey < todayKey ? `באיחור ${dueKey.slice(8, 10)}.${dueKey.slice(5, 7)}` : "להיום" }); }); if (!picks.length) {
      body.append(empty("אין משימות להיום"));
      return;
    }
    picks.forEach((pick) => {
      const task = byId.get(pick.id);
      const row = el("div", "home-day-row");
      row.append(el("span", "home-day-time", task.status === "done" ? "✓" : pick.label));
      row.append(el("span", "home-day-text", task.title || "משימה ללא שם")); if (task.due_at) { const dueDate = new Date(task.due_at); if (!Number.isNaN(dueDate.getTime())) { const fmt = new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Jerusalem", year: "numeric", month: "2-digit", day: "2-digit" }); const dp = Object.fromEntries(fmt.formatToParts(dueDate).map((x) => [x.type, x.value])); const tp = Object.fromEntries(fmt.formatToParts(new Date()).map((x) => [x.type, x.value])); const dueKey = `${dp.year}-${dp.month}-${dp.day}`; const todayKey = `${tp.year}-${tp.month}-${tp.day}`; const ddmm = `${dp.day}.${dp.month}`; const isToday = dueKey === todayKey; const isLate = dueKey < todayKey; if (task.status !== "done" && (pick.label === "להיום" || (pick.label || "").startsWith("באיחור"))) row.firstElementChild?.remove(); const dueTag = el("span", `home-due home-due--${isLate ? "late" : isToday ? "today" : "soon"}`, isToday ? "היום" : isLate ? `באיחור · ${ddmm}` : ddmm); dueTag.style.whiteSpace = "nowrap"; dueTag.style.flex = "0 0 auto"; if (isToday) { dueTag.style.color = "var(--brand-purple-ink)"; dueTag.style.background = "var(--purple-bg)"; } row.append(dueTag); } } const actions = el("div", "home-day-task-actions"); const doneBtn = el("button", "home-day-task-btn home-day-task-done", "✓ בוצע"); doneBtn.type = "button"; doneBtn.disabled = task.status === "done"; doneBtn.setAttribute("aria-label", `סמן כבוצע: ${task.title || "משימה ללא שם"}`); const deleteBtn = el("button", "home-day-task-btn home-day-task-delete", "מחיקה"); deleteBtn.type = "button"; deleteBtn.setAttribute("aria-label", `מחק משימה: ${task.title || "משימה ללא שם"}`); const buttons = [doneBtn, deleteBtn]; doneBtn.addEventListener("click", () => completeHomeTask(task, buttons)); deleteBtn.addEventListener("click", () => deleteHomeTask(task, buttons)); actions.append(doneBtn, deleteBtn); row.append(actions);
      body.append(row);
    });
  }

  function renderUpcomingTasks() { const body = document.getElementById("home-today-tasks-body"); if (!body || !state.myDay) return; const plan = state.myDay.plan || {}; const picked = new Set([plan.main_task_id, plan.secondary_task_id_1, plan.secondary_task_id_2].filter(Boolean)); const fmt = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Jerusalem", year: "numeric", month: "2-digit", day: "2-digit" }); const todayKey = fmt.format(new Date()); const limitDate = new Date(todayKey + "T12:00:00Z"); limitDate.setUTCDate(limitDate.getUTCDate() + 4); const limitKey = limitDate.toISOString().slice(0, 10); const upcoming = (state.myDay.tasks || []).filter((task) => { if (!task || task.status === "done" || !task.due_at || picked.has(task.id)) return false; const dueKey = fmt.format(new Date(task.due_at)); task._dueKey = dueKey; return dueKey > todayKey && dueKey <= limitKey; }).sort((a, b) => (a._dueKey < b._dueKey ? -1 : a._dueKey > b._dueKey ? 1 : 0)); if (!upcoming.length) return; if (body.textContent.includes("אין משימות להיום")) body.replaceChildren(); const heading = el("div", "home-card-sub", "בקרוב"); body.append(heading); upcoming.forEach((task) => { const row = el("div", "home-day-row home-day-upcoming-row"); const parts = task._dueKey.split("-"); row.append(el("span", "home-day-time", parts[2] + "." + parts[1])); row.append(el("span", "home-day-text", task.title || "משימה ללא שם")); const doneBtn = el("button", "home-day-task-btn home-day-task-done", "✓ בוצע"); doneBtn.type = "button"; doneBtn.addEventListener("click", async () => { doneBtn.disabled = true; try { await homeTaskRequest(task, "PATCH"); row.remove(); if (!body.querySelector(".home-day-upcoming-row")) heading.remove(); } catch (err) { doneBtn.disabled = false; } }); const delBtn = el("button", "home-day-task-btn home-day-task-delete", "מחיקה"); delBtn.type = "button"; delBtn.addEventListener("click", async () => { delBtn.disabled = true; try { await homeTaskRequest(task, "DELETE"); row.remove(); if (!body.querySelector(".home-day-upcoming-row")) heading.remove(); } catch (err) { delBtn.disabled = false; } }); row.append(doneBtn, delBtn); body.append(row); }); } document.addEventListener("idea:my-day", (e) => {
    document.addEventListener("idea:my-day", (e) => { state.myDay = e.detail; renderTodayTasks(); renderUpcomingTasks(); });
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
    if (state.events === null) return;
    const now = new Date();
    const today = state.events
      .filter((e) => sameLocalDay(e.start, now))
      .filter((e) => !e.end || !e.end.includes("T") || new Date(e.end) > now);
    const blocks = [el("div", "home-card-sub", today.length ? `${today.length} פגישות שנשארו היום` : "אין עוד פגישות היום")];
    const conflicted = new Set(state.conflicts.flat().map((e) => e.id));
    for (const event of today) {
      const kind = state.keys ? eventKind(event, state.keys) : "personal";
      const row = el("div", `home-day-row home-day-row--${kind}${conflicted.has(event.id) ? " home-day-row--conflict" : ""}`);
      const time = event.start.includes("T")
        ? new Date(event.start).toLocaleTimeString("he-IL", { hour: "2-digit", minute: "2-digit" })
        : "כל היום";
      row.append(el("span", "home-day-time", time), el("span", "home-day-text", event.summary));
      if (state.keys) row.append(eventTag(event, state.keys));
      blocks.push(row);
    }
    if (state.conflicts.length) {
      blocks.push(el("div", "home-day-alert", `${state.conflicts.length} התנגשויות ביומן ב־7 הימים הקרובים`));
    }
    $("home-day-body").replaceChildren(...blocks);
  }

  function dueWord(due, now) {
    const d = new Date(due);
    if (d < now) return ["באיחור", "late"];
    const day = (x) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();
    const diff = Math.round((day(d) - day(now)) / 86400000);
    if (diff === 0) return ["היום", "today"];
    if (diff === 1) return ["מחר", "soon"];
    return [formatTrelloDue(due), "soon"];
  }

  function renderUrgent() {
    const body = $("home-urgent-body"); if (!body) return;
    if (!state.board) {
      body.replaceChildren(empty("טרלו לא מחובר או לא זמין כרגע."));
      return;
    }
    const now = new Date();
    const soon = now.getTime() + DUE_SOON_HOURS * 3600000;
    const due = trelloCards(state.board)
      .filter(({ card }) => card.due && !card.due_complete && new Date(card.due).getTime() <= soon)
      .sort((a, b) => new Date(a.card.due) - new Date(b.card.due));
    if (!due.length) {
      body.replaceChildren(empty("אין משימות באיחור או ב־48 השעות הקרובות."));
      return;
    }
    const rows = due.slice(0, 6).map(({ card, list }) => {
      const row = el("div", "home-day-row");
      const text = el("span", "home-day-text");
      text.append(cardLink(card, "home-link"), el("span", "home-day-sub", list));
      const [word, tone] = dueWord(card.due, now);
      row.append(text, el("span", `home-due home-due--${tone}`, word));
      return row;
    });
    if (due.length > 6) rows.push(el("div", "home-day-more", `ועוד ${due.length - 6}`));
    body.replaceChildren(...rows);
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
      meta.append(el("span", "", `${list} · ${done}/${total} סעיפים`), el("strong", "home-project-pct", `${Math.round((done / total) * 100)}%`));
      row.append(head, meter, meta);
      return row;
    });
    if (projects.length > MAX_PROJECTS) rows.push(el("div", "home-day-more", `ועוד ${projects.length - MAX_PROJECTS} בלוח`));
    body.replaceChildren(...rows);
  }

  document.addEventListener("idea:trello", (e) => {
    state.board = e.detail;
    renderProjects();
    renderUrgent();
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

// Client file tabs: overview / tasks / meetings / money / documents /
// details. Every field and control stays where app.js expects it; the tabs
// only show one group at a time, and the file opens on the overview each time.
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

  modal.addEventListener("client-tab", (e) => select(e.detail));

  new MutationObserver(() => {
    if (!modal.hidden) select("overview");
  }).observe(modal, { attributes: true, attributeFilter: ["hidden"] });
})();
