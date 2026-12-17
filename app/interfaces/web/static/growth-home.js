// GROWTH summary on the home screen: leads in treatment and media +
// management spend against the defined budget, for the active program.
// Read-only; clicking a tile opens the GROWTH screen. Reuses the cash panel
// look.
(function () {
  const section = document.getElementById("growth-home");
  if (!section) return;

  const OPEN_STATUSES = [
    "new",
    "contacted",
    "relevant",
    "meeting_scheduled",
    "meeting_held",
    "proposal_sent",
    "negotiation",
  ];
  const REFRESH_MS = 120_000;
  const points = document.getElementById("growth-home-points");
  const message = document.getElementById("growth-home-message");
  const title = document.getElementById("growth-home-title");
  const money = new Intl.NumberFormat("he-IL", {
    style: "currency",
    currency: "ILS",
    maximumFractionDigits: 0,
  });
  const number = new Intl.NumberFormat("he-IL");

  function tile(label, value, note, tone, extra) {
    const card = document.createElement("button");
    card.type = "button";
    card.className = `cash-point growth-home-point${tone ? ` cash-point--${tone}` : ""}`;
    card.innerHTML = `<div class="cash-point-label"></div><div class="cash-point-value"></div>`;
    card.querySelector(".cash-point-label").textContent = label;
    card.querySelector(".cash-point-value").textContent = value;
    if (extra) card.appendChild(extra);
    if (note) {
      const noteEl = document.createElement("div");
      noteEl.className = "cash-point-note";
      noteEl.textContent = note;
      card.appendChild(noteEl);
    }
    card.addEventListener("click", openGrowth);
    return card;
  }

  function meter(ratio, over) {
    const bar = document.createElement("div");
    bar.className = `growth-home-meter${over ? " growth-home-meter--over" : ""}`;
    bar.setAttribute("role", "img");
    bar.setAttribute("aria-label", `${Math.round(ratio * 100)}% מהתקציב`);
    const fill = document.createElement("span");
    fill.style.width = `${Math.min(100, Math.max(0, ratio * 100))}%`;
    bar.appendChild(fill);
    return bar;
  }

  function openGrowth() {
    const nav = document.querySelector('[data-nav="growth"]');
    if (nav) nav.click();
  }

  function pickProgram(programs) {
    const active = programs.filter((p) => p.status === "active");
    const pool = active.length ? active : programs.filter((p) => p.status !== "closed");
    return pool.sort((a, b) => (a.start_date < b.start_date ? 1 : -1))[0] || null;
  }

  async function leadCount(programId, statuses) {
    const query = new URLSearchParams({ program_id: programId, limit: "1" });
    statuses.forEach((s) => query.append("status", s));
    const page = await apiFetch(`/growth/leads?${query}`);
    return page.total;
  }

  function showMessage(text) {
    points.replaceChildren();
    message.textContent = text;
    message.hidden = false;
  }

  async function load() {
    let programs;
    try {
      programs = await apiFetch("/growth/programs");
    } catch {
      section.hidden = true; // not signed in yet
      return;
    }
    section.hidden = false;
    const program = pickProgram(programs);
    if (!program) {
      title.textContent = "צמיחה";
      showMessage("עדיין אין תוכנית צמיחה פעילה. אפשר לפתוח אחת במסך צמיחה.");
      return;
    }
    title.textContent = `צמיחה · ${program.name}`;
    try {
      const [open, fresh, budget] = await Promise.all([
        leadCount(program.id, OPEN_STATUSES),
        leadCount(program.id, ["new"]),
        apiFetch(`/growth/programs/${program.id}/budget`),
      ]);
      const window = budget.windows.find((w) => w.period === "program") || budget.windows[0];
      const spent = Number(window ? window.total_accrued_net : 0);
      const total = window && window.total_budget_net != null ? Number(window.total_budget_net) : null;

      const leadsTile = tile(
        "לידים בטיפול",
        number.format(open),
        fresh ? `${number.format(fresh)} חדשים שעוד לא טופלו` : "אין לידים חדשים שממתינים",
        "",
      );
      let budgetTile;
      if (total) {
        const ratio = spent / total;
        const over = window.over_budget;
        budgetTile = tile(
          "תקציב שיצא",
          `${money.format(spent)} מתוך ${money.format(total)}`,
          over
            ? `חריגה של ${money.format(spent - total)}`
            : `${Math.round(ratio * 100)}% · נשארו ${money.format(total - spent)}`,
          over ? "danger" : "",
          meter(ratio, over),
        );
      } else {
        budgetTile = tile(
          "תקציב שיצא",
          money.format(spent),
          "לא הוגדר תקציב. אפשר להגדיר בלשונית יעדים.",
          "",
        );
      }
      points.replaceChildren(leadsTile, budgetTile);
      message.hidden = true;
    } catch {
      showMessage("לא הצלחתי לטעון את נתוני הצמיחה.");
    }
  }

  load();
  setInterval(load, REFRESH_MS);
  window.addEventListener("focus", load);
})();
