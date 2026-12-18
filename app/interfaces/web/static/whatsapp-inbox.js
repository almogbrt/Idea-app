// WhatsApp inbox screen: client messages logged by the webhook, grouped
// by sender, newest conversation first. Read-only — replying still happens
// through Edith / the WhatsApp app.
(function () {
  const list = document.getElementById("whatsapp-list");
  const empty = document.getElementById("whatsapp-empty");
  const refreshBtn = document.getElementById("whatsapp-refresh-btn");
  if (!list || !empty || !refreshBtn) return;

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  function formatPhone(phone) {
    // Stored as international digits (9725XXXXXXXX); show a local-looking
    // number when it's Israeli, keep the raw digits otherwise.
    if (/^972\d{9}$/.test(phone)) return "0" + phone.slice(3);
    return phone;
  }

  function formatTime(iso) {
    const date = new Date(iso);
    if (Number.isNaN(date.getTime())) return "";
    return date.toLocaleString("he-IL", {
      day: "2-digit",
      month: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  function render(messages) {
    list.replaceChildren();
    empty.hidden = messages.length > 0;
    if (!messages.length) return;

    // API returns newest first; group by sender, keeping that order for
    // both the conversations and the messages inside each one.
    const conversations = new Map();
    for (const message of messages) {
      if (!conversations.has(message.phone_number)) {
        conversations.set(message.phone_number, []);
      }
      conversations.get(message.phone_number).push(message);
    }

    for (const [phone, thread] of conversations) {
      const card = el("article", "whatsapp-thread");
      const head = el("div", "whatsapp-thread-head");
      const phoneEl = el("span", "whatsapp-thread-phone", formatPhone(phone));
      phoneEl.dir = "ltr";
      head.append(phoneEl, el("span", "whatsapp-thread-count", `${thread.length} הודעות`));
      card.append(head);

      for (const message of thread) {
        const row = el(
          "div",
          `whatsapp-message whatsapp-message--${message.direction === "outbound" ? "outbound" : "inbound"}`
        );
        const meta = el("div", "whatsapp-message-meta");
        meta.append(
          el("span", "whatsapp-message-direction", message.direction === "outbound" ? "נשלחה" : "התקבלה"),
          el("time", "whatsapp-message-time", formatTime(message.created_at))
        );
        row.append(meta, el("p", "whatsapp-message-body", message.content));
        card.append(row);
      }
      list.append(card);
    }
  }

  async function load() {
    refreshBtn.disabled = true;
    try {
      const response = await fetch("/api/v1/whatsapp/inbox?limit=100", {
        credentials: "include",
        headers: { "Content-Type": "application/json" },
      });
      if (!response.ok) throw new Error(String(response.status));
      render(await response.json());
    } catch {
      list.replaceChildren();
      empty.hidden = false;
      empty.textContent = "לא הצלחנו לטעון את הפניות. נסה לרענן, או התחבר מחדש עם Google.";
    } finally {
      refreshBtn.disabled = false;
    }
  }

  refreshBtn.addEventListener("click", load);
  document
    .querySelectorAll('.nav-item[data-nav="whatsapp"], .page-tab[data-nav="whatsapp"]')
    .forEach((item) => item.addEventListener("click", load));
})();
