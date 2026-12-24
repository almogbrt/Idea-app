const API_BASE = "/api/v1";

const els = {
  authStatus: document.getElementById("auth-status"),
  greetingName: document.getElementById("greeting-name"),
  greetingPhrase: document.getElementById("greeting-phrase"),
  greetingSub: document.getElementById("greeting-sub"),
  userName: document.getElementById("user-name"),
  userAvatar: document.getElementById("user-avatar"),
  chatForm: document.getElementById("chat-form"),
  chatInput: document.getElementById("chat-input"),
  voiceInputBtn: document.getElementById("voice-input-btn"),
  speakRepliesBtn: document.getElementById("speak-replies-btn"),
  chatWindow: document.getElementById("chat-window"),
  navBadgeTasks: document.getElementById("nav-badge-tasks"),
  navBadgeClients: document.getElementById("nav-badge-clients"),
  tasksProgressSummary: document.getElementById("tasks-progress-summary"),
  tasksProgressGaugeWrap: document.getElementById("tasks-progress-gauge-wrap"),
  tasksProgressGauge: document.getElementById("tasks-progress-gauge"),
  tasksProgressEmpty: document.getElementById("tasks-progress-empty"),
  tasksUncategorizedWindow: document.getElementById("tasks-uncategorized-window"),
  tasksUncategorizedList: document.getElementById("tasks-uncategorized-list"),
  tasksManagerialList: document.getElementById("tasks-managerial-list"),
  tasksManagerialEmpty: document.getElementById("tasks-managerial-empty"),
  tasksManagerialShowAllBtn: document.getElementById("tasks-managerial-show-all-btn"),
  tasksManagerialClientFilter: document.getElementById("tasks-managerial-client-filter"),
  tasksManagerialUrgencyFilter: document.getElementById("tasks-managerial-urgency-filter"),
  tasksOperationalList: document.getElementById("tasks-operational-list"),
  tasksOperationalEmpty: document.getElementById("tasks-operational-empty"),
  tasksOperationalShowAllBtn: document.getElementById("tasks-operational-show-all-btn"),
  tasksOperationalClientFilter: document.getElementById("tasks-operational-client-filter"),
  tasksOperationalUrgencyFilter: document.getElementById("tasks-operational-urgency-filter"),
  listModal: document.getElementById("list-modal"),
  listModalTitle: document.getElementById("list-modal-title"),
  listModalBody: document.getElementById("list-modal-body"),
  listModalClose: document.getElementById("list-modal-close"),
  shell: document.getElementById("shell"),
  sidebarToggle: document.getElementById("sidebar-toggle"),
  sidebarBackdrop: document.getElementById("sidebar-backdrop"),
  clientsGrid: document.getElementById("clients-grid"),
  clientsEmpty: document.getElementById("clients-empty"),
  newClientBtn: document.getElementById("new-client-btn"),
  newClientModal: document.getElementById("new-client-modal"),
  newClientName: document.getElementById("new-client-name"),
  newClientSave: document.getElementById("new-client-save"),
  newClientCancel: document.getElementById("new-client-cancel"),
  clientModal: document.getElementById("client-modal"),
  clientModalName: document.getElementById("client-modal-name"),
  clientModalAvatar: document.getElementById("client-modal-avatar"),
  clientModalLogoInput: document.getElementById("client-modal-logo-input"),
  clientEditName: document.getElementById("client-edit-name"),
  clientEditEmail: document.getElementById("client-edit-email"),
  clientEditPhone: document.getElementById("client-edit-phone"),
  clientEditNotes: document.getElementById("client-edit-notes"),
  clientModalAttachments: document.getElementById("client-modal-attachments"),
  clientModalAttachmentsEmpty: document.getElementById("client-modal-attachments-empty"),
  clientModalAttachmentInput: document.getElementById("client-modal-attachment-input"),
  clientModalTrelloSelect: document.getElementById("client-modal-trello-select"),
  clientModalTrello: document.getElementById("client-modal-trello"),
  clientModalTrelloTask: document.getElementById("client-modal-trello-task"),
  clientModalTrelloTaskAdd: document.getElementById("client-modal-trello-task-add"),
  clientModalSave: document.getElementById("client-modal-save"),
  clientModalCancel: document.getElementById("client-modal-cancel"),
  clientModalDelete: document.getElementById("client-modal-delete"),
  clientModalNewMeetingBtn: document.getElementById("client-modal-new-meeting-btn"),
  newTaskBtn: document.getElementById("new-task-btn"),
  newTaskModal: document.getElementById("new-task-modal"),
  newTaskTitle: document.getElementById("new-task-title"),
  newTaskStartAt: document.getElementById("new-task-start-at"),
  newTaskDueAt: document.getElementById("new-task-due-at"),
  newTaskCategory: document.getElementById("new-task-category"),
  newTaskUrgency: document.getElementById("new-task-urgency"),
  newTaskClient: document.getElementById("new-task-client"),
  newTaskClientOptions: document.getElementById("new-task-client-options"),
  newTaskSave: document.getElementById("new-task-save"),
  newTaskCancel: document.getElementById("new-task-cancel"),
  editTaskModal: document.getElementById("edit-task-modal"),
  editTaskTitle: document.getElementById("edit-task-title"),
  editTaskStartAt: document.getElementById("edit-task-start-at"),
  editTaskDueAt: document.getElementById("edit-task-due-at"),
  editTaskProject: document.getElementById("edit-task-project"),
  editTaskClient: document.getElementById("edit-task-client"),
  editTaskClientOptions: document.getElementById("edit-task-client-options"),
  editTaskCategory: document.getElementById("edit-task-category"),
  editTaskUrgency: document.getElementById("edit-task-urgency"),
  editTaskSave: document.getElementById("edit-task-save"),
  editTaskCancel: document.getElementById("edit-task-cancel"),
  editTaskDelete: document.getElementById("edit-task-delete"),
  notificationsBtn: document.getElementById("notifications-btn"),
  notificationsBadge: document.getElementById("notifications-badge"),
  notificationsPanel: document.getElementById("notifications-panel"),
  notificationsList: document.getElementById("notifications-list"),
  notificationsEmpty: document.getElementById("notifications-empty"),
  notificationsMarkAll: document.getElementById("notifications-mark-all"),
  notificationsWrap: document.querySelector(".notifications-wrap"),
  calendarList: document.getElementById("calendar-list"),
  calendarConflicts: document.getElementById("calendar-conflicts"),
  calendarEmpty: document.getElementById("calendar-empty"),
  cashFlowCard: document.getElementById("cash-flow-card"),
  cashFlowEmpty: document.getElementById("cash-flow-empty"),
  cashFlowBalance: document.getElementById("cash-flow-balance"),
  cashFlowFixedExpenses: document.getElementById("cash-flow-fixed-expenses"),
  cashFlowDues: document.getElementById("cash-flow-dues"),
  cashFlowProjected: document.getElementById("cash-flow-projected"),
  forecastBlock: document.getElementById("forecast-block"),
  forecastCurrentLabel: document.getElementById("forecast-current-label"),
  forecastCurrent: document.getElementById("forecast-current"),
  forecastTableBody: document.getElementById("forecast-table-body"),
  cashPanel: document.getElementById("cash-panel"),
  cashPanelTitle: document.getElementById("cash-panel-title"),
  cashPanelUpdated: document.getElementById("cash-panel-updated"),
  cashPanelSheet: document.getElementById("cash-panel-sheet"),
  cashPanelDetails: document.getElementById("cash-panel-details"),
  cashPanelPoints: document.getElementById("cash-panel-points"),
  cashPanelMessage: document.getElementById("cash-panel-message"),
  forecastMonthsToggle: document.getElementById("forecast-months-toggle"),
  dailyCash: document.getElementById("daily-cash"),
  dailyCashUpdated: document.getElementById("daily-cash-updated"),
  dailyCashSummary: document.getElementById("daily-cash-summary"),
  dailyCashOverdue: document.getElementById("daily-cash-overdue"),
  dailyCashBody: document.getElementById("daily-cash-body"),
  dailyCashMore: document.getElementById("daily-cash-more"),
  dailyCashMoreLabel: document.getElementById("daily-cash-more-label"),
  dailyCashMoreBody: document.getElementById("daily-cash-more-body"),
  dailyCashMessage: document.getElementById("daily-cash-message"),
  trelloBoard: document.getElementById("trello-board"),
  trelloEmpty: document.getElementById("trello-empty"),
  trelloBoardLink: document.getElementById("trello-board-link"),
  trelloRefreshBtn: document.getElementById("trello-refresh-btn"),
  trelloSizeBtn: document.getElementById("trello-size-btn"),
  newEventBtn: document.getElementById("new-event-btn"),
  newEventModal: document.getElementById("new-event-modal"),
  newEventSummary: document.getElementById("new-event-summary"),
  newEventStart: document.getElementById("new-event-start"),
  newEventEnd: document.getElementById("new-event-end"),
  newEventDescription: document.getElementById("new-event-description"),
  newEventSave: document.getElementById("new-event-save"),
  newEventCancel: document.getElementById("new-event-cancel"),
  showMonthBtn: document.getElementById("show-month-btn"),
  calendarMonthModal: document.getElementById("calendar-month-modal"),
  monthViewTitle: document.getElementById("month-view-title"),
  monthPrevBtn: document.getElementById("month-prev-btn"),
  monthNextBtn: document.getElementById("month-next-btn"),
  monthViewClose: document.getElementById("month-view-close"),
  monthGrid: document.getElementById("month-grid"),
  installAppBtn: document.getElementById("install-app-btn"),
  dashboardView: document.getElementById("dashboard-view"),
  myDayView: document.getElementById("my-day-view"),
  focusView: document.getElementById("focus-view"),
  myDayInboxInput: document.getElementById("my-day-inbox-input"),
  myDayInboxDue: document.getElementById("my-day-inbox-due"),
  myDayInboxUrgent: document.getElementById("my-day-inbox-urgent"),
  myDayInboxAdd: document.getElementById("my-day-inbox-add"),
  myDayGoalInput: document.getElementById("my-day-goal-input"),
  myDayGoalAdd: document.getElementById("my-day-goal-add"),
  myDayGoalsList: document.getElementById("my-day-goals-list"),
  myDayPicker: document.getElementById("my-day-picker"),
  myDayLockBtn: document.getElementById("my-day-lock-btn"),
  myDayPickerSection: document.getElementById("my-day-picker-section"),
  myDayLockedSection: document.getElementById("my-day-locked-section"),
  myDayLockedTasks: document.getElementById("my-day-locked-tasks"),
  myDaySummaryBtn: document.getElementById("my-day-summary-btn"),
  myDaySummaryContent: document.getElementById("my-day-summary-content"),
  urgentSwapModal: document.getElementById("urgent-swap-modal"),
  urgentSwapBumpedSelect: document.getElementById("urgent-swap-bumped-select"),
  urgentSwapDeliverable: document.getElementById("urgent-swap-deliverable"),
  urgentSwapNextStep: document.getElementById("urgent-swap-next-step"),
  urgentSwapMinutes: document.getElementById("urgent-swap-minutes"),
  urgentSwapImportance: document.getElementById("urgent-swap-importance"),
  urgentSwapGoal: document.getElementById("urgent-swap-goal"),
  urgentSwapSave: document.getElementById("urgent-swap-save"),
  urgentSwapCancel: document.getElementById("urgent-swap-cancel"),
  focusTaskTitle: document.getElementById("focus-task-title"),
  focusDeliverable: document.getElementById("focus-deliverable"),
  focusTimer: document.getElementById("focus-timer"),
  focusNextStepInput: document.getElementById("focus-next-step-input"),
  focusDoneBtn: document.getElementById("focus-done-btn"),
  focusStuckBtn: document.getElementById("focus-stuck-btn"),
  focusBreakBtn: document.getElementById("focus-break-btn"),
  stuckReasonModal: document.getElementById("stuck-reason-modal"),
  stuckReasonCancel: document.getElementById("stuck-reason-cancel"),
};

let isAuthenticated = false;
let currentUserEmail = "";

const PROJECT_TYPE_LABELS = { consulting: "ייעוץ", mentoring: "ליווי", setup: "הקמה" };
const CLIENT_STATUS_LABELS = { active: "פעיל", paused: "מושהה", done: "סיים" };
const CLIENT_ENGAGEMENT_LABELS = { mentoring: "ליווי", project: "פרויקט" };

// Status and engagement chips, shared by the client cards and the client file.
function clientStatusChipsHtml(client) {
  const status = client.status || "active";
  let html = `<span class="client-status-chip client-status-chip--${status}">${CLIENT_STATUS_LABELS[status] || status}</span>`;
  if (client.engagement) {
    html += `<span class="client-status-chip client-status-chip--engagement">${CLIENT_ENGAGEMENT_LABELS[client.engagement] || client.engagement}</span>`;
  }
  return html;
}

const TOOL_LABELS = {
  drive_list_files: "חיפש קבצים ב-Drive",
  drive_get_file_content: "קרא קובץ מ-Drive",
  drive_create_file: "יצר קובץ ב-Drive",
  drive_share_file: "שיתף קובץ ב-Drive",
  gmail_list_recent_emails: "בדק מיילים",
  gmail_get_email: "קרא מייל",
  gmail_send_email: "שלח מייל",
  calendar_list_upcoming_events: "בדק את היומן",
  calendar_create_event: "קבע פגישה ביומן",
  calendar_delete_event: "מחק פגישה מהיומן",
  sheets_read_range: "קרא נתונים מ-Sheets",
  sheets_write_range: "עדכן נתונים ב-Sheets",
  sheets_append_row: "הוסיף שורה ב-Sheets",
  sheets_create_spreadsheet: "יצר גיליון חדש",
  workspace_create_client: "יצר לקוח חדש",
  workspace_update_client: "עדכן פרטי לקוח",
  workspace_get_client_detail: "הציג היסטוריית לקוח",
  workspace_create_project: "יצר פרויקט חדש",
  workspace_update_project_type: "עדכן סוג פרויקט",
  workspace_list_projects: "הציג פרויקטים",
  workspace_create_task: "יצר משימה חדשה",
  workspace_update_task_status: "עדכן סטטוס משימה",
  workspace_set_task_due_date: "עדכן תאריך יעד למשימה",
  workspace_list_tasks: "הציג משימות",
  trello_get_board: "בדק את הלוח בטרלו",
  trello_create_card: "יצר כרטיס בטרלו",
  trello_create_list: "יצר רשימה בטרלו",
  trello_add_task: "הוסיף משימה לכרטיס בטרלו",
  trello_complete_task: "סימן משימה בכרטיס כבוצעה",
  trello_move_card: "העביר כרטיס בטרלו",
  trello_complete_card: "סימן משימה כבוצעה בטרלו",
  trello_archive_card: "ארכב כרטיס בטרלו",
};

// Cloud Run answers 502/503/504 while an instance starts or restarts; a
// read that hits that moment is simply retried once.
const RETRYABLE_STATUSES = new Set([502, 503, 504]);

async function apiFetch(path, options = {}) {
  const doFetch = () =>
    fetch(`${API_BASE}${path}`, {
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      ...options,
    });
  let response = await doFetch();
  const isRead = !options.method || options.method.toUpperCase() === "GET";
  if (isRead && RETRYABLE_STATUSES.has(response.status)) {
    await new Promise((resolve) => setTimeout(resolve, 1500));
    response = await doFetch();
  }
  if (!response.ok) {
    const error = await response.json().catch(() => ({ message: response.statusText }));
    throw new Error(error.message || `בקשה נכשלה (שגיאת שרת ${response.status})`);
  }
  if (response.status === 204) return null;
  return response.json();
}

function relativeTime(isoString) {
  const diffMs = Date.now() - new Date(isoString).getTime();
  const minutes = Math.floor(diffMs / 60000);
  if (minutes < 1) return "עכשיו";
  if (minutes < 60) return `לפני ${minutes} דקות`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `לפני ${hours} שעות`;
  const days = Math.floor(hours / 24);
  return `לפני ${days} ימים`;
}

const PAGE_TITLES = {
  home: "ראשי",
  chat: "שיחה עם אידית",
  "my-day": "היום שלי",
  tasks: "משימות",
  clients: "לקוחות",
  whatsapp: "פניות WhatsApp",
  growth: "צמיחה · GROWTH60",
  marketing: "שיווק ותכנון",
  calendar: "יומן",
  finance: "כספים",
};

function setNavActive(name) {
  document.querySelectorAll(".nav-item, .page-tab").forEach((el) => {
    const on = el.dataset.nav === name;
    el.classList.toggle("active", on);
    if (on) el.setAttribute("aria-current", "page");
    else el.removeAttribute("aria-current");
  });
  const title = PAGE_TITLES[name];
  if (title) {
    document.getElementById("page-title").textContent = title;
    document.title = `${title} · IDEA OS`;
  }
  const tab = document.querySelector(`.page-tab[data-nav="${name}"]`);
  if (tab) tab.scrollIntoView({ block: "nearest", inline: "nearest" });
}

// The dashboard is split into pages (home, tasks, clients, calendar,
// finance): each top-level block lists the pages it belongs to in
// data-pages, so switching a page shows only its blocks instead of
// scrolling one long screen.
function showDashboardPage(page) {
  setAppMode("dashboard");
  els.dashboardView.dataset.page = page;
  els.dashboardView.querySelectorAll(":scope > [data-pages]").forEach((el) => {
    el.classList.toggle("page-off", !el.dataset.pages.split(" ").includes(page));
  });
  window.scrollTo({ top: 0 });
}

function setAppMode(mode) {
  document.body.dataset.appMode = mode;
  els.dashboardView.hidden = mode !== "dashboard";
  els.myDayView.hidden = mode !== "my-day";
  els.focusView.hidden = mode !== "focus";
  const growthView = document.getElementById("growth-view");
  if (growthView) growthView.hidden = mode !== "growth";
}

function closeSidebar() {
  els.shell.classList.remove("sidebar-open");
}

els.sidebarToggle.addEventListener("click", () => {
  els.shell.classList.toggle("sidebar-open");
});
els.sidebarBackdrop.addEventListener("click", closeSidebar);

function timeOfDayGreeting() {
  const hour = new Date().getHours();
  if (hour >= 5 && hour < 12) return "בוקר טוב";
  if (hour >= 12 && hour < 17) return "צהריים טובים";
  if (hour >= 17 && hour < 21) return "ערב טוב";
  return "לילה טוב";
}

const MOTIVATIONAL_QUOTES = [
  "אני כאן כדי להוציא דברים מהכוח אל הפועל.",
  "כל צעד קטן היום הוא ניצחון גדול מחר.",
  "המשמעת עושה את ההבדל בין חלום למציאות.",
  "היום הוא ההזדמנות שלך להתקדם עוד קצת.",
  "עקביות מנצחת מוטיבציה רגעית.",
  "כל משימה שסגרת היום היא לבנה בבניין שלך.",
  "לא חייבים להרגיש מוכנים כדי להתחיל, מספיק להתחיל כדי להרגיש מוכנים.",
  "ההצלחה נבנית מהחלטות קטנות שחוזרות על עצמן כל יום.",
  "התקדמות, לא שלמות.",
  "בוס טוב מתמקד במה שבשליטתו — וזה מספיק כדי לנצח את היום.",
  "כל יום הוא דף חדש לכתוב עליו הישג.",
  "מי שממשיך לצעוד, מגיע.",
];

function motivationalQuoteOfTheDay() {
  const now = new Date();
  const startOfYear = new Date(now.getFullYear(), 0, 0);
  const dayOfYear = Math.floor((now - startOfYear) / 86400000);
  return MOTIVATIONAL_QUOTES[dayOfYear % MOTIVATIONAL_QUOTES.length];
}

function speakText(text) {
  if (!("speechSynthesis" in window) || !text) return;
  // Calling speak() in the same tick right after cancel() is a known
  // Chrome/Android quirk that silently drops the new utterance — deferring
  // to the next tick reliably avoids it.
  window.speechSynthesis.cancel();
  setTimeout(() => {
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = "he-IL";
    window.speechSynthesis.speak(utterance);
  }, 60);
}

let hasSpokenGreeting = false;

function speakGreeting() {
  if (hasSpokenGreeting) return;
  hasSpokenGreeting = true;
  speakText("שלום בוס");
}

const SPEAK_REPLIES_STORAGE_KEY = "idea_os_speak_replies";
let speakRepliesEnabled = localStorage.getItem(SPEAK_REPLIES_STORAGE_KEY) === "true";

function updateSpeakRepliesBtn() {
  if (!("speechSynthesis" in window)) {
    els.speakRepliesBtn.hidden = true;
    return;
  }
  els.speakRepliesBtn.classList.toggle("active", speakRepliesEnabled);
  els.speakRepliesBtn.title = speakRepliesEnabled
    ? "הקראת תשובות Edith בקול (פעיל — לחץ לכיבוי)"
    : "הקראת תשובות Edith בקול";
}

els.speakRepliesBtn.addEventListener("click", () => {
  speakRepliesEnabled = !speakRepliesEnabled;
  localStorage.setItem(SPEAK_REPLIES_STORAGE_KEY, String(speakRepliesEnabled));
  updateSpeakRepliesBtn();
  if (!speakRepliesEnabled) window.speechSynthesis.cancel();
});

updateSpeakRepliesBtn();

async function checkAuth() {
  try {
    const user = await apiFetch("/auth/google/me");
    isAuthenticated = true;
    currentUserEmail = user.email || "";
    els.authStatus.innerHTML = `מחובר כ-${user.name}`;
    const greeting = timeOfDayGreeting();
    els.greetingPhrase.textContent = greeting;
    els.greetingName.textContent = user.name;
    els.greetingSub.textContent = motivationalQuoteOfTheDay();
    els.userName.textContent = user.name;
    els.userAvatar.textContent = user.name.charAt(0).toUpperCase();
    speakGreeting();
  } catch {
    isAuthenticated = false;
    els.authStatus.innerHTML = `<a href="${API_BASE}/auth/google/login">התחבר עם Google</a>`;
  }
}

function addBubble(role, text) {
  const bubble = document.createElement("div");
  bubble.className = `bubble ${role}`;
  bubble.textContent = text;
  els.chatWindow.appendChild(bubble);
  els.chatWindow.scrollIntoView({ behavior: "smooth", block: "end" });
  return bubble;
}

function addToolTrace(toolCalls) {
  if (!toolCalls || toolCalls.length === 0) return;
  const trace = document.createElement("div");
  trace.className = "tool-trace";
  trace.textContent = `בוצע: ${toolCalls.map((t) => TOOL_LABELS[t.tool_name] || t.tool_name).join(", ")}`;
  els.chatWindow.appendChild(trace);
}

let conversationId = null;

async function sendCommand(text) {
  if (!isAuthenticated) {
    addBubble("assistant", "יש להתחבר עם Google כדי לדבר עם Edith.");
    return;
  }
  addBubble("user", text);
  try {
    const data = await apiFetch("/chat/commands", {
      method: "POST",
      body: JSON.stringify({ text, conversation_id: conversationId }),
    });
    conversationId = data.conversation_id;
    addBubble("assistant", data.reply);
    if (speakRepliesEnabled) speakText(data.reply);
    addToolTrace(data.tool_calls_made);
    refreshWorkspace();
  } catch (err) {
    addBubble("error", err.message);
  }
}

els.chatForm.addEventListener("submit", (event) => {
  event.preventDefault();
  stopVoiceCaptureFor(els.chatInput);
  const text = els.chatInput.value.trim();
  if (!text) return;
  els.chatInput.value = "";
  sendCommand(text);
});

const SpeechRecognitionCtor = window.SpeechRecognition || window.webkitSpeechRecognition;
let voiceRecognition = null;
let isRecording = false;
let voiceFinalTranscript = "";
let voiceTargetInput = null;
let voiceTargetBtn = null;

// If the given input is actively being dictated into, stop the recognizer
// and immediately forget the target — otherwise a speech result already in
// flight can land just after the caller clears the input (e.g. on submit)
// and silently refill it right back.
function stopVoiceCaptureFor(inputEl) {
  if (voiceTargetInput !== inputEl) return;
  if (isRecording) {
    isRecording = false;
    voiceRecognition.stop();
  }
  // Null the target even if recording had just stopped on its own — a
  // final "result" event can still be in flight for a moment after stop().
  voiceTargetInput = null;
}

if (SpeechRecognitionCtor) {
  els.voiceInputBtn.hidden = false;

  voiceRecognition = new SpeechRecognitionCtor();
  voiceRecognition.lang = "he-IL";
  // continuous:true triggers a well-known Android Chrome bug where the
  // engine periodically restarts internally and re-emits already-final
  // results, tripling the transcript. Each recognition session only
  // captures one utterance instead; "end" restarts it manually so dictation
  // still feels continuous, without that duplication bug.
  voiceRecognition.continuous = false;
  voiceRecognition.interimResults = true;

  voiceRecognition.addEventListener("result", (event) => {
    if (!voiceTargetInput) return;
    let interimTranscript = "";
    for (let i = event.resultIndex; i < event.results.length; i++) {
      const result = event.results[i];
      if (result.isFinal) {
        voiceFinalTranscript += result[0].transcript;
      } else {
        interimTranscript += result[0].transcript;
      }
    }
    voiceTargetInput.value = voiceFinalTranscript + interimTranscript;
  });

  voiceRecognition.addEventListener("error", (event) => {
    if (event.error === "not-allowed" || event.error === "service-not-allowed") {
      alert("אין הרשאה למיקרופון. אפשר הרשאת מיקרופון לאתר בהגדרות הדפדפן ונסה שוב.");
      isRecording = false;
    } else if (event.error !== "no-speech" && event.error !== "aborted") {
      alert("לא הצלחתי להקליט. נסה שוב.");
      isRecording = false;
    }
  });

  voiceRecognition.addEventListener("end", () => {
    if (isRecording) {
      voiceRecognition.start();
      return;
    }
    voiceTargetBtn.classList.remove("recording");
  });

  const toggleVoiceCapture = (inputEl, btnEl) => {
    if (isRecording) {
      isRecording = false;
      voiceRecognition.stop();
      return;
    }
    voiceFinalTranscript = "";
    inputEl.value = "";
    voiceTargetInput = inputEl;
    voiceTargetBtn = btnEl;
    isRecording = true;
    btnEl.classList.add("recording");
    voiceRecognition.start();
  };

  els.voiceInputBtn.addEventListener("click", () => {
    toggleVoiceCapture(els.chatInput, els.voiceInputBtn);
  });
}

document.querySelectorAll(".nav-item, .page-tab").forEach((item) => {
  if (item.tagName === "A") return; // real links (e.g. Gmail) navigate on their own
  item.addEventListener("click", () => {
    const target = item.dataset.nav;
    setNavActive(target);
    closeSidebar();
    if (target === "my-day") {
      setAppMode("my-day");
      refreshMyDay();
      return;
    }
    if (target === "growth" && window.GrowthModule) {
      setAppMode("growth");
      window.GrowthModule.open();
      return;
    }
    const pages = ["home", "chat", "tasks", "clients", "whatsapp", "marketing", "calendar", "finance"];
    if (!pages.includes(target)) {
      showDashboardPage("home");
      addBubble("assistant", "האזור הזה עוד לא זמין — בקרוב.");
      return;
    }
    showDashboardPage(target);
    if (target === "chat") els.chatInput.focus();
    if (target === "finance") {
      loadCashFlow();
      loadCashFlowForecast();
      loadDailyCashFlow();
    }
  });
});

let newTaskClientsList = [];

els.newTaskBtn.addEventListener("click", async () => {
  els.newTaskModal.hidden = false;
  els.newTaskTitle.value = "";
  els.newTaskStartAt.value = "";
  els.newTaskDueAt.value = "";
  els.newTaskCategory.value = "";
  els.newTaskUrgency.value = "";
  els.newTaskClient.value = "";
  els.newTaskTitle.focus();
  try {
    newTaskClientsList = await apiFetch("/clients");
    els.newTaskClientOptions.innerHTML = newTaskClientsList
      .map((c) => `<option value="${escapeHtml(c.name)}"></option>`)
      .join("");
  } catch {
    // not authenticated yet
  }
});
els.newTaskCancel.addEventListener("click", () => {
  els.newTaskModal.hidden = true;
});
els.newTaskSave.addEventListener("click", async () => {
  const title = els.newTaskTitle.value.trim();
  const startValue = els.newTaskStartAt.value;
  const dueValue = els.newTaskDueAt.value;
  const category = els.newTaskCategory.value;
  if (!title) return;
  if (!startValue || !dueValue) {
    alert("צריך להזין גם זמן התחלה וגם זמן סיום למשימה.");
    return;
  }
  if (!category) {
    alert("צריך לבחור סוג משימה — ניהולי או תפעולי.");
    return;
  }
  try {
    const clientId = await resolveClientIdByName(els.newTaskClient.value, newTaskClientsList);
    await apiFetch("/tasks", {
      method: "POST",
      body: JSON.stringify({
        title,
        start_at: new Date(startValue).toISOString(),
        due_at: new Date(dueValue).toISOString(),
        category,
        urgency: els.newTaskUrgency.value || null,
        client_id: clientId,
      }),
    });
    els.newTaskModal.hidden = true;
    refreshWorkspace();
  } catch (err) {
    alert(err.message);
  }
});

els.newEventBtn.addEventListener("click", () => {
  els.newEventModal.hidden = false;
  els.newEventSummary.value = "";
  els.newEventStart.value = "";
  els.newEventEnd.value = "";
  els.newEventDescription.value = "";
  els.newEventSummary.focus();
});
els.newEventCancel.addEventListener("click", () => {
  els.newEventModal.hidden = true;
});
els.newEventSave.addEventListener("click", async () => {
  const summary = els.newEventSummary.value.trim();
  const startValue = els.newEventStart.value;
  const endValue = els.newEventEnd.value;
  if (!summary || !startValue || !endValue) {
    alert("צריך נושא, זמן התחלה וזמן סיום.");
    return;
  }
  try {
    await apiFetch("/calendar/events", {
      method: "POST",
      body: JSON.stringify({
        summary,
        start_time: new Date(startValue).toISOString(),
        end_time: new Date(endValue).toISOString(),
        description: els.newEventDescription.value.trim() || null,
      }),
    });
    els.newEventModal.hidden = true;
    loadCalendar();
    loadDashboardSummary();
  } catch (err) {
    alert(err.message);
  }
});

function openListModal(title, items, buildFn, { emptyText = "אין פריטים להצגה.", theadHtml } = {}) {
  els.listModalTitle.textContent = title;
  els.listModalBody.innerHTML = "";
  if (items.length === 0) {
    els.listModalBody.innerHTML = `<div class="empty-state">${escapeHtml(emptyText)}</div>`;
  } else if (theadHtml) {
    const table = document.createElement("table");
    table.className = "files-table";
    table.innerHTML = `<thead>${theadHtml}</thead>`;
    const tbody = document.createElement("tbody");
    for (const item of items) tbody.appendChild(buildFn(item));
    table.appendChild(tbody);
    els.listModalBody.appendChild(table);
  } else {
    for (const item of items) els.listModalBody.appendChild(buildFn(item));
  }
  els.listModal.hidden = false;
}

els.listModalClose.addEventListener("click", () => {
  els.listModal.hidden = true;
});

// Renders only the first `limit` items in `container`; wires `showAllBtn`
// (shown only when there are more) to open the full list in `list-modal`,
// since re-fetching everything just to render 3 of them would be wasteful.
function renderWithShowAll(
  container,
  items,
  buildFn,
  { limit = 3, showAllBtn, title, emptyText, theadHtml } = {}
) {
  container.innerHTML = "";
  for (const item of items.slice(0, limit)) container.appendChild(buildFn(item));
  if (showAllBtn) {
    showAllBtn.hidden = items.length <= limit;
    showAllBtn.onclick = () => openListModal(title, items, buildFn, { emptyText, theadHtml });
  }
}

els.newClientBtn.addEventListener("click", () => {
  els.newClientModal.hidden = false;
  els.newClientName.value = "";
  els.newClientName.focus();
});
els.newClientCancel.addEventListener("click", () => {
  els.newClientModal.hidden = true;
});
els.newClientSave.addEventListener("click", async () => {
  const name = els.newClientName.value.trim();
  if (!name) return;
  try {
    await apiFetch("/clients", { method: "POST", body: JSON.stringify({ name }) });
    els.newClientModal.hidden = true;
    loadClients();
    loadDashboardSummary();
  } catch (err) {
    alert(err.message);
  }
});

let currentClientId = null;

function setClientModalAvatar(client) {
  const html = client.has_logo
    ? `<img id="client-modal-avatar" class="client-avatar client-avatar--large" src="${API_BASE}/clients/${client.id}/logo" alt="" />`
    : `<span id="client-modal-avatar" class="client-avatar client-avatar--large client-avatar--placeholder">${escapeHtml(client.name ? client.name.charAt(0).toUpperCase() : "?")}</span>`;
  els.clientModalAvatar.outerHTML = html;
  els.clientModalAvatar = document.getElementById("client-modal-avatar");
}

async function openClientModal(clientId, { tab } = {}) {
  try {
    const detail = await apiFetch(`/clients/${clientId}`);
    currentClientId = clientId;
    els.clientModalName.textContent = detail.client.name;
    setClientModalAvatar(detail.client);
    els.clientEditName.value = detail.client.name;
    document.getElementById("client-edit-status").value = detail.client.status || "active";
    document.getElementById("client-edit-engagement").value = detail.client.engagement || "";
    document.getElementById("client-modal-badges").innerHTML = clientStatusChipsHtml(detail.client);
    els.clientEditEmail.value = detail.client.email || "";
    els.clientEditPhone.value = detail.client.phone || "";
    els.clientEditNotes.value = detail.client.notes || "";

    renderClientModalAttachments(detail.attachments);
    renderClientTrello(detail.client);
    // client-file.js draws the overview and money tabs from this.
    els.clientModal.dispatchEvent(new CustomEvent("client-open", { detail }));

    els.clientModal.hidden = false;
    if (tab === "tasks") {
      // After the file's own reset to the details tab (a MutationObserver).
      requestAnimationFrame(() => {
        els.clientModal.dispatchEvent(new CustomEvent("client-tab", { detail: tab }));
        els.clientModalTrelloTask.focus();
      });
    }
  } catch (err) {
    alert(err.message);
  }
}

function buildClientModalTaskRow(task) {
  const row = document.createElement("div");
  row.className = `client-modal-list-item client-modal-task-item${task.status === "done" ? " done" : ""}`;
  const checkbox = document.createElement("input");
  checkbox.type = "checkbox";
  checkbox.checked = task.status === "done";
  checkbox.addEventListener("change", async (event) => {
    event.stopPropagation();
    await apiFetch(`/tasks/${task.id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status: checkbox.checked ? "done" : "open" }),
    });
    loadTasks();
    loadDashboardSummary();
    openClientModal(currentClientId);
  });
  const title = document.createElement("span");
  title.className = "client-modal-task-title";
  title.textContent = task.title;
  title.addEventListener("click", () => {
    editTaskOpenedFromClientBoard = true;
    els.clientModal.hidden = true;
    openEditTaskModal(task.id);
  });
  row.appendChild(checkbox);
  row.appendChild(title);
  const badge = dueDateBadge(task);
  if (badge) row.appendChild(badge);
  const deleteBtn = document.createElement("button");
  deleteBtn.type = "button";
  deleteBtn.className = "task-delete-btn";
  deleteBtn.title = "מחיקת משימה";
  deleteBtn.textContent = "✕";
  deleteBtn.addEventListener("click", async (event) => {
    event.stopPropagation();
    if (!confirm(`למחוק את המשימה "${task.title}"?`)) return;
    await apiFetch(`/tasks/${task.id}`, { method: "DELETE" });
    loadTasks();
    loadDashboardSummary();
    openClientModal(currentClientId);
  });
  row.appendChild(deleteBtn);
  return row;
}

els.clientModalNewMeetingBtn.addEventListener("click", () => {
  els.newEventModal.hidden = false;
  els.newEventSummary.value = `פגישה עם ${els.clientModalName.textContent}`;
  els.newEventStart.value = "";
  els.newEventEnd.value = "";
  els.newEventDescription.value = "";
  els.newEventStart.focus();
});

els.clientModalCancel.addEventListener("click", () => {
  els.clientModal.hidden = true;
});
els.clientModalSave.addEventListener("click", async () => {
  if (!currentClientId) return;
  try {
    await apiFetch(`/clients/${currentClientId}`, {
      method: "PATCH",
      body: JSON.stringify({
        name: els.clientEditName.value.trim() || null,
        email: els.clientEditEmail.value.trim() || null,
        phone: els.clientEditPhone.value.trim() || null,
        notes: els.clientEditNotes.value.trim() || null,
        status: document.getElementById("client-edit-status").value,
        engagement: document.getElementById("client-edit-engagement").value,
      }),
    });
    els.clientModal.hidden = true;
    loadClients();
  } catch (err) {
    alert(err.message);
  }
});

async function uploadClientLogo(clientId, file) {
  const formData = new FormData();
  formData.append("logo", file);
  const response = await fetch(`${API_BASE}/clients/${clientId}/logo`, {
    method: "POST",
    credentials: "include",
    body: formData,
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({ message: response.statusText }));
    throw new Error(error.message || "העלאת הלוגו נכשלה");
  }
  return response.json();
}

els.clientModalLogoInput.addEventListener("change", async () => {
  const file = els.clientModalLogoInput.files[0];
  if (!file || !currentClientId) return;
  try {
    const updated = await uploadClientLogo(currentClientId, file);
    setClientModalAvatar(updated);
    loadClients();
  } catch (err) {
    alert(err.message);
  } finally {
    els.clientModalLogoInput.value = "";
  }
});

function renderClientModalAttachments(attachments) {
  els.clientModalAttachments.innerHTML = "";
  els.clientModalAttachmentsEmpty.hidden = attachments.length > 0;
  for (const attachment of attachments) {
    const row = document.createElement("div");
    row.className = "client-modal-list-item client-modal-attachment-item";

    const icon = document.createElement("span");
    icon.className = "client-modal-attachment-icon";
    const linked = Boolean(attachment.web_url);
    icon.textContent = linked ? "🔗" : attachment.mime_type.startsWith("image/") ? "🖼️" : "📄";
    row.appendChild(icon);

    const link = document.createElement("a");
    link.className = "client-modal-attachment-name";
    // A linked Drive file opens in Drive; an uploaded one downloads from us.
    link.href = linked && attachment.web_url.startsWith("https://")
      ? attachment.web_url
      : `${API_BASE}/clients/${currentClientId}/attachments/${attachment.id}`;
    link.target = "_blank";
    link.rel = "noopener";
    link.textContent = attachment.filename;
    row.appendChild(link);

    const time = document.createElement("span");
    time.className = "client-modal-attachment-time";
    time.textContent = relativeTime(attachment.created_at);
    row.appendChild(time);

    const deleteBtn = document.createElement("button");
    deleteBtn.type = "button";
    deleteBtn.className = "task-delete-btn";
    deleteBtn.title = linked ? "הסרת קישור" : "מחיקת קובץ";
    deleteBtn.textContent = "✕";
    deleteBtn.addEventListener("click", async () => {
      const question = linked
        ? `להסיר את הקישור ל-"${attachment.filename}"? הקובץ עצמו יישאר ב-Drive.`
        : `למחוק את "${attachment.filename}"?`;
      if (!confirm(question)) return;
      try {
        await apiFetch(`/clients/${currentClientId}/attachments/${attachment.id}`, {
          method: "DELETE",
        });
        openClientModal(currentClientId);
      } catch (err) {
        alert(err.message);
      }
    });
    row.appendChild(deleteBtn);

    els.clientModalAttachments.appendChild(row);
  }
}

async function uploadClientAttachment(clientId, file) {
  const formData = new FormData();
  formData.append("file", file);
  const response = await fetch(`${API_BASE}/clients/${clientId}/attachments`, {
    method: "POST",
    credentials: "include",
    body: formData,
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({ message: response.statusText }));
    throw new Error(error.message || "העלאת הקובץ נכשלה");
  }
  return response.json();
}

els.clientModalAttachmentInput.addEventListener("change", async () => {
  const files = Array.from(els.clientModalAttachmentInput.files);
  if (!files.length || !currentClientId) return;
  try {
    for (const file of files) {
      await uploadClientAttachment(currentClientId, file);
    }
    openClientModal(currentClientId);
  } catch (err) {
    alert(err.message);
  } finally {
    els.clientModalAttachmentInput.value = "";
  }
});

document.getElementById("client-modal-attachment-link")?.addEventListener("click", async () => {
  if (!currentClientId) return;
  const url = prompt("הדבק קישור לקובץ ב-Google Drive (Sheets, Docs, PDF ועוד):");
  if (!url || !url.trim()) return;
  try {
    await apiFetch(`/clients/${currentClientId}/attachments/link`, {
      method: "POST",
      body: JSON.stringify({ url: url.trim() }),
    });
    openClientModal(currentClientId);
  } catch (err) {
    alert(err.message);
  }
});

els.clientModalDelete.addEventListener("click", async () => {
  if (!currentClientId) return;
  if (!confirm(`למחוק את הלקוח "${els.clientModalName.textContent}"? הפרויקטים והמשימות שלו יישארו, רק הקישור ללקוח יוסר.`)) {
    return;
  }
  try {
    await apiFetch(`/clients/${currentClientId}`, { method: "DELETE" });
    els.clientModal.hidden = true;
    loadClients();
    loadTasks();
    loadDashboardSummary();
  } catch (err) {
    alert(err.message);
  }
});

async function loadDashboardSummary() {
  try {
    const summary = await apiFetch("/dashboard/summary");
    els.navBadgeTasks.textContent = summary.open_tasks;
    els.navBadgeClients.textContent = summary.total_clients;
  } catch {
    // not authenticated yet — leave placeholders
  }
}

function dueDateBadge(task) {
  if (!task.due_at) return null;
  const due = new Date(task.due_at);
  const badge = document.createElement("span");
  badge.className = "task-due";
  badge.textContent = due.toLocaleString("he-IL", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
  if (task.status !== "done") {
    const diffHours = (due.getTime() - Date.now()) / 3600000;
    if (diffHours < 0) badge.classList.add("task-due--overdue");
    else if (diffHours <= 24) badge.classList.add("task-due--soon");
  }
  return badge;
}

let currentTasks = [];

function sortTasksForDisplay(tasks) {
  const dueTime = (task) => (task.due_at ? new Date(task.due_at).getTime() : Infinity);
  const open = tasks.filter((t) => t.status !== "done").sort((a, b) => dueTime(a) - dueTime(b));
  const done = tasks
    .filter((t) => t.status === "done")
    .sort((a, b) => dueTime(b) - dueTime(a));
  return { open, done };
}

function computeTimerDeadline(task) {
  if (!task.start_at || !task.due_at || !task.timer_started_at) return null;
  const duration = new Date(task.due_at).getTime() - new Date(task.start_at).getTime();
  return new Date(task.timer_started_at).getTime() + duration;
}

function formatCountdown(ms) {
  const totalSeconds = Math.max(0, Math.round(ms / 1000));
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${minutes}:${String(seconds).padStart(2, "0")}`;
}

function requestNotificationPermissionOnce() {
  if (!("Notification" in window)) return;
  if (Notification.permission === "default") {
    Notification.requestPermission();
  }
}

function showTimerExpiredNotification(title) {
  if (!("Notification" in window) || Notification.permission !== "granted") return;
  new Notification("נגמר הזמן למשימה", { body: title || "" });
}

function playTimerExpiredSound() {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const oscillator = ctx.createOscillator();
    const gain = ctx.createGain();
    oscillator.type = "sine";
    oscillator.frequency.value = 880;
    gain.gain.setValueAtTime(0.15, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.6);
    oscillator.connect(gain);
    gain.connect(ctx.destination);
    oscillator.start();
    oscillator.stop(ctx.currentTime + 0.6);
  } catch {
    // sound is a nice-to-have — never let it break the timer itself
  }
}

function tickTaskTimers() {
  const now = Date.now();
  document.querySelectorAll(".task-timer").forEach((el) => {
    if (el.dataset.alerted === "true") return;
    const remaining = Number(el.dataset.deadline) - now;
    if (remaining > 0) {
      el.textContent = formatCountdown(remaining);
      return;
    }
    el.dataset.alerted = "true";
    el.textContent = "⏰ נגמר הזמן!";
    const card = el.closest(".task-card");
    if (card) card.classList.add("task-card--timer-expired");
    playTimerExpiredSound();
    showTimerExpiredNotification(el.dataset.taskTitle || "");
  });
}

function buildTaskTimerRow(task) {
  const row = document.createElement("div");
  row.className = "task-timer-row";

  if (task.status === "in_progress" && task.timer_started_at) {
    const deadline = computeTimerDeadline(task);
    const countdown = document.createElement("span");
    countdown.className = "task-timer";
    countdown.dataset.deadline = String(deadline);
    countdown.dataset.taskTitle = task.title;
    countdown.textContent = formatCountdown(deadline - Date.now());
    row.appendChild(countdown);

    const stopBtn = document.createElement("button");
    stopBtn.type = "button";
    stopBtn.className = "task-timer-btn task-timer-btn--stop";
    stopBtn.textContent = "⏹ עצירה";
    stopBtn.addEventListener("click", async (event) => {
      event.stopPropagation();
      await apiFetch(`/tasks/${task.id}/timer/stop`, { method: "POST" });
      loadTasks();
    });
    row.appendChild(stopBtn);
  } else {
    const startBtn = document.createElement("button");
    startBtn.type = "button";
    startBtn.className = "task-timer-btn task-timer-btn--start";
    startBtn.textContent = "▶ התחלה";
    startBtn.addEventListener("click", async (event) => {
      event.stopPropagation();
      requestNotificationPermissionOnce();
      await apiFetch(`/tasks/${task.id}/timer/start`, { method: "POST" });
      loadTasks();
    });
    row.appendChild(startBtn);
  }
  return row;
}

function buildTaskCard(task, clientNameById) {
  const isTiming = task.status === "in_progress" && task.timer_started_at;
  const card = document.createElement("div");
  card.className = `task-card${task.status === "done" ? " done" : ""}${
    isTiming ? " task-card--timing" : ""
  }`;

  const top = document.createElement("div");
  top.className = "task-card-top";
  const checkbox = document.createElement("input");
  checkbox.type = "checkbox";
  checkbox.checked = task.status === "done";
  checkbox.addEventListener("change", async () => {
    await apiFetch(`/tasks/${task.id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status: checkbox.checked ? "done" : "open" }),
    });
    loadTasks();
    loadDashboardSummary();
  });
  top.appendChild(checkbox);
  const deleteBtn = document.createElement("button");
  deleteBtn.type = "button";
  deleteBtn.className = "task-delete-btn";
  deleteBtn.title = "מחיקת משימה";
  deleteBtn.textContent = "✕";
  deleteBtn.addEventListener("click", async (event) => {
    event.stopPropagation();
    if (!confirm(`למחוק את המשימה "${task.title}"?`)) return;
    await apiFetch(`/tasks/${task.id}`, { method: "DELETE" });
    loadTasks();
    loadDashboardSummary();
  });
  top.appendChild(deleteBtn);
  const doneBtn = document.createElement("button");
  doneBtn.type = "button";
  doneBtn.className = "btn btn--ghost btn--small task-done-btn";
  doneBtn.style.marginInlineStart = "auto";
  doneBtn.textContent = task.status === "done" ? "↩ פתח מחדש" : "✓ בוצע";
  doneBtn.title = task.status === "done" ? "פתיחה מחדש של המשימה" : "סימון המשימה כבוצעה";
  doneBtn.addEventListener("click", async (event) => {
    event.stopPropagation();
    await apiFetch(`/tasks/${task.id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status: task.status === "done" ? "open" : "done" }),
    });
    loadTasks();
    loadDashboardSummary();
  });
  deleteBtn.textContent = "הסרה";
  deleteBtn.className = "btn btn--ghost btn--small task-remove-btn";
  top.insertBefore(doneBtn, deleteBtn);
  card.appendChild(top);

  const title = document.createElement("span");
  title.className = "task-title";
  title.textContent = task.title;
  title.addEventListener("click", () => openEditTaskModal(task.id));
  card.appendChild(title);

  if (task.status !== "done" && task.start_at && task.due_at) {
    card.appendChild(buildTaskTimerRow(task));
  }

  const footer = document.createElement("div");
  footer.className = "task-card-footer";
  if (task.client_id && clientNameById.has(task.client_id)) {
    const clientBadge = document.createElement("span");
    clientBadge.className = "task-client-badge";
    clientBadge.textContent = clientNameById.get(task.client_id);
    footer.appendChild(clientBadge);
  }
  if (task.urgency) {
    const urgencyBadge = document.createElement("span");
    urgencyBadge.className = `task-urgency-badge task-urgency-badge--${task.urgency}`;
    urgencyBadge.textContent = TASK_URGENCY_LABELS[task.urgency] || task.urgency;
    footer.appendChild(urgencyBadge);
  }
  const badge = dueDateBadge(task);
  footer.appendChild(badge || Object.assign(document.createElement("span"), {
    className: "task-due task-due--none",
    textContent: "ללא תאריך",
  }));
  card.appendChild(footer);

  return card;
}

let taskClientNameById = new Map();

const TASK_CATEGORY_LABELS = { managerial: "ניהולי", operational: "תפעולי" };
const TASK_URGENCY_LABELS = { tracking: "במעקב", urgent: "דחוף", not_urgent: "לא דחוף" };

function buildUncategorizedTaskCard(task, clientNameById) {
  const card = buildTaskCard(task, clientNameById);
  const classifyRow = document.createElement("div");
  classifyRow.className = "task-classify-row";
  for (const [value, label] of Object.entries(TASK_CATEGORY_LABELS)) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn btn--ghost btn--small";
    btn.textContent = label;
    btn.addEventListener("click", async (event) => {
      event.stopPropagation();
      await apiFetch(`/tasks/${task.id}/category`, {
        method: "PATCH",
        body: JSON.stringify({ category: value }),
      });
      loadTasks();
    });
    classifyRow.appendChild(btn);
  }
  card.appendChild(classifyRow);
  return card;
}

function populateClientFilter(selectEl, clientsList) {
  const previousValue = selectEl.value;
  selectEl.innerHTML = '<option value="">כל הלקוחות</option>';
  for (const client of clientsList) {
    const option = document.createElement("option");
    option.value = client.id;
    option.textContent = client.name;
    selectEl.appendChild(option);
  }
  if (clientsList.some((c) => c.id === previousValue)) {
    selectEl.value = previousValue;
  }
}

function renderTaskCategoryWindow(
  category,
  { listEl, emptyEl, showAllBtn, clientFilterEl, urgencyFilterEl, emptyLabel }
) {
  const filterClientId = clientFilterEl.value;
  const filterUrgency = urgencyFilterEl.value;
  let filteredTasks = currentTasks.filter((t) => t.category === category);
  if (filterClientId) filteredTasks = filteredTasks.filter((t) => t.client_id === filterClientId);
  if (filterUrgency) filteredTasks = filteredTasks.filter((t) => t.urgency === filterUrgency);
  emptyEl.hidden = filteredTasks.length > 0;
  emptyEl.textContent = filterClientId || filterUrgency ? "אין משימות מתאימות לסינון." : emptyLabel;

  const { open, done } = sortTasksForDisplay(filteredTasks);
  renderWithShowAll(
    listEl,
    [...open, ...done],
    (task) => buildTaskCard(task, taskClientNameById),
    {
      showAllBtn,
      title: category === "managerial" ? "כל המשימות הניהוליות" : "כל המשימות התפעוליות",
      emptyText: emptyLabel,
    }
  );
}

function renderTasksList() {
  const uncategorized = currentTasks.filter((t) => !t.category);
  els.tasksUncategorizedWindow.hidden = uncategorized.length === 0;
  els.tasksUncategorizedList.innerHTML = "";
  for (const task of uncategorized) {
    els.tasksUncategorizedList.appendChild(buildUncategorizedTaskCard(task, taskClientNameById));
  }

  renderTaskCategoryWindow("managerial", {
    listEl: els.tasksManagerialList,
    emptyEl: els.tasksManagerialEmpty,
    showAllBtn: els.tasksManagerialShowAllBtn,
    clientFilterEl: els.tasksManagerialClientFilter,
    urgencyFilterEl: els.tasksManagerialUrgencyFilter,
    emptyLabel: "עדיין אין משימות ניהוליות.",
  });
  renderTaskCategoryWindow("operational", {
    listEl: els.tasksOperationalList,
    emptyEl: els.tasksOperationalEmpty,
    showAllBtn: els.tasksOperationalShowAllBtn,
    clientFilterEl: els.tasksOperationalClientFilter,
    urgencyFilterEl: els.tasksOperationalUrgencyFilter,
    emptyLabel: "עדיין אין משימות תפעוליות.",
  });
}

els.tasksManagerialClientFilter.addEventListener("change", renderTasksList);
els.tasksOperationalClientFilter.addEventListener("change", renderTasksList);
els.tasksManagerialUrgencyFilter.addEventListener("change", renderTasksList);
els.tasksOperationalUrgencyFilter.addEventListener("change", renderTasksList);

// The home dashboard widgets (home-dashboard.js) render from the data the
// loaders below already fetch, so the home screen adds no API calls.
function emitHomeData(name, detail) {
  document.dispatchEvent(new CustomEvent(`idea:${name}`, { detail }));
}

async function loadTasks() {
  try {
    const [tasks, clientsList] = await Promise.all([apiFetch("/tasks"), apiFetch("/clients")]);
    currentTasks = tasks;
    taskClientNameById = new Map(clientsList.map((c) => [c.id, c.name]));
    populateClientFilter(els.tasksManagerialClientFilter, clientsList);
    populateClientFilter(els.tasksOperationalClientFilter, clientsList);
    renderTasksList();
    loadTasksProgress();
  } catch {
    // not authenticated yet
  }
}

async function loadTasksProgress() {
  try {
    const progress = await apiFetch("/tasks/progress/monthly");
    renderTasksProgressChart(progress);
  } catch {
    // not authenticated yet
  }
}

function renderTasksProgressChart(progress) {
  const { total_tasks: totalTasks, daily_completed: dailyCompleted } = progress;

  if (totalTasks === 0) {
    els.tasksProgressGaugeWrap.hidden = true;
    els.tasksProgressSummary.hidden = true;
    els.tasksProgressEmpty.hidden = false;
    return;
  }
  els.tasksProgressEmpty.hidden = true;
  els.tasksProgressGaugeWrap.hidden = false;
  els.tasksProgressSummary.hidden = false;

  const completedSoFar = dailyCompleted[dailyCompleted.length - 1] || 0;
  const percent = Math.max(0, Math.min(100, Math.round((completedSoFar / totalTasks) * 100)));
  els.tasksProgressSummary.textContent = `${completedSoFar} מתוך ${totalTasks} משימות הושלמו החודש`;

  // Semicircular speedometer: 0 points left (180°), 100 points right (0°).
  const cx = 150;
  const cy = 140;
  const r = 105;
  const angleForPercent = (value) => (180 - (value / 100) * 180) * (Math.PI / 180);
  const pointAt = (value, radius) => {
    const angle = angleForPercent(value);
    return [cx + radius * Math.cos(angle), cy - radius * Math.sin(angle)];
  };
  const arcPath = (fromPercent, toPercent) => {
    const [x1, y1] = pointAt(fromPercent, r);
    const [x2, y2] = pointAt(toPercent, r);
    const largeArc = toPercent - fromPercent > 50 ? 1 : 0;
    return `M${x1.toFixed(1)},${y1.toFixed(1)} A${r},${r} 0 ${largeArc} 1 ${x2.toFixed(1)},${y2.toFixed(1)}`;
  };

  const GAP = 1;
  const zones = [
    { from: 0, to: 40 - GAP, cls: "gauge-zone-danger" },
    { from: 40 + GAP, to: 70 - GAP, cls: "gauge-zone-warning" },
    { from: 70 + GAP, to: 100, cls: "gauge-zone-good" },
  ];
  const zonePaths = zones
    .map((z) => `<path d="${arcPath(z.from, z.to)}" class="gauge-track-zone ${z.cls}" />`)
    .join("");

  const [needleX, needleY] = pointAt(percent, r * 0.82);

  const tickLabels = [0, 50, 100]
    .map((v) => {
      const [x, y] = pointAt(v, r + 20);
      return `<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" class="gauge-tick-label" text-anchor="middle" dominant-baseline="middle">${v}</text>`;
    })
    .join("");

  els.tasksProgressGauge.innerHTML = `
    ${zonePaths}
    <line x1="${cx}" y1="${cy}" x2="${needleX.toFixed(1)}" y2="${needleY.toFixed(1)}" class="gauge-needle" />
    <circle cx="${cx}" cy="${cy}" r="9" class="gauge-pivot" />
    ${tickLabels}
    <text x="${cx}" y="${cy + 45}" class="gauge-percent-value" text-anchor="middle">${percent}<tspan class="gauge-percent-suffix"> %</tspan></text>
  `;
}

function toDatetimeLocalValue(isoString) {
  const date = new Date(isoString);
  const yyyy = date.getFullYear();
  const mm = String(date.getMonth() + 1).padStart(2, "0");
  const dd = String(date.getDate()).padStart(2, "0");
  const hh = String(date.getHours()).padStart(2, "0");
  const min = String(date.getMinutes()).padStart(2, "0");
  return `${yyyy}-${mm}-${dd}T${hh}:${min}`;
}

let currentEditTaskId = null;
let editTaskOpenedFromClientBoard = false;
let editTaskClientsList = [];

async function openEditTaskModal(taskId) {
  const task = currentTasks.find((t) => t.id === taskId);
  if (!task) return;
  currentEditTaskId = taskId;

  try {
    const [projects, clientsList] = await Promise.all([
      apiFetch("/projects"),
      apiFetch("/clients"),
    ]);
    els.editTaskProject.innerHTML =
      '<option value="">ללא פרויקט</option>' +
      projects
        .map((p) => `<option value="${p.id}">${escapeHtml(p.name)}</option>`)
        .join("");
    editTaskClientsList = clientsList;
    els.editTaskClientOptions.innerHTML = clientsList
      .map((c) => `<option value="${escapeHtml(c.name)}"></option>`)
      .join("");
  } catch (err) {
    alert(err.message);
    return;
  }

  const currentClient = editTaskClientsList.find((c) => c.id === task.client_id);
  els.editTaskTitle.value = task.title;
  els.editTaskStartAt.value = task.start_at ? toDatetimeLocalValue(task.start_at) : "";
  els.editTaskDueAt.value = task.due_at ? toDatetimeLocalValue(task.due_at) : "";
  els.editTaskProject.value = task.project_id || "";
  els.editTaskClient.value = currentClient ? currentClient.name : "";
  els.editTaskCategory.value = task.category || "";
  els.editTaskUrgency.value = task.urgency || "";
  els.editTaskModal.hidden = false;
}

async function resolveClientIdByName(name, clientsList) {
  const trimmed = name.trim();
  if (!trimmed) return null;
  const existing = clientsList.find((c) => c.name.toLowerCase() === trimmed.toLowerCase());
  if (existing) return existing.id;
  const created = await apiFetch("/clients", {
    method: "POST",
    body: JSON.stringify({ name: trimmed }),
  });
  clientsList.push(created);
  return created.id;
}

function returnToClientBoardIfNeeded() {
  if (editTaskOpenedFromClientBoard && currentClientId) {
    editTaskOpenedFromClientBoard = false;
    openClientModal(currentClientId);
  }
}

els.editTaskCancel.addEventListener("click", () => {
  els.editTaskModal.hidden = true;
  returnToClientBoardIfNeeded();
});

els.editTaskSave.addEventListener("click", async () => {
  if (!currentEditTaskId) return;
  const title = els.editTaskTitle.value.trim();
  if (!title) return;
  try {
    const startValue = els.editTaskStartAt.value;
    const dueValue = els.editTaskDueAt.value;
    const clientId = await resolveClientIdByName(els.editTaskClient.value, editTaskClientsList);
    await apiFetch(`/tasks/${currentEditTaskId}`, {
      method: "PATCH",
      body: JSON.stringify({
        title,
        start_at: startValue ? new Date(startValue).toISOString() : null,
        due_at: dueValue ? new Date(dueValue).toISOString() : null,
        project_id: els.editTaskProject.value || null,
        client_id: clientId,
        category: els.editTaskCategory.value || null,
        urgency: els.editTaskUrgency.value || null,
      }),
    });
    els.editTaskModal.hidden = true;
    loadTasks();
    loadClients();
    loadDashboardSummary();
    returnToClientBoardIfNeeded();
  } catch (err) {
    alert(err.message);
  }
});

els.editTaskDelete.addEventListener("click", async () => {
  if (!currentEditTaskId) return;
  const task = currentTasks.find((t) => t.id === currentEditTaskId);
  if (!confirm(`למחוק את המשימה "${task ? task.title : ""}"?`)) return;
  try {
    await apiFetch(`/tasks/${currentEditTaskId}`, { method: "DELETE" });
    els.editTaskModal.hidden = true;
    loadTasks();
    loadDashboardSummary();
    returnToClientBoardIfNeeded();
  } catch (err) {
    alert(err.message);
  }
});

function clientAvatarHtml(client, sizeClass) {
  const sizeCls = sizeClass ? ` ${sizeClass}` : "";
  if (client.has_logo) {
    return `<img class="client-avatar${sizeCls}" src="${API_BASE}/clients/${client.id}/logo" alt="" />`;
  }
  const initial = client.name ? client.name.charAt(0).toUpperCase() : "?";
  return `<span class="client-avatar client-avatar--placeholder${sizeCls}">${escapeHtml(initial)}</span>`;
}

function clientHealthStatus(clientTasks) {
  // Same overdue/soon/fine convention already used for individual task due
  // badges — just aggregated across a client's open tasks instead of one.
  const now = Date.now();
  let hasOverdue = false;
  let hasSoon = false;
  for (const t of clientTasks) {
    if (t.status === "done" || !t.due_at) continue;
    const diffHours = (new Date(t.due_at).getTime() - now) / 3600000;
    if (diffHours < 0) hasOverdue = true;
    else if (diffHours <= 24) hasSoon = true;
  }
  if (hasOverdue) return "red";
  if (hasSoon) return "yellow";
  return "green";
}

async function loadClients() {
  try {
    const [clientsList, tasks, projects] = await Promise.all([
      apiFetch("/clients"),
      apiFetch("/tasks"),
      apiFetch("/projects"),
    ]);
    const tasksByClient = new Map();
    for (const t of tasks) {
      if (!t.client_id) continue;
      if (!tasksByClient.has(t.client_id)) tasksByClient.set(t.client_id, []);
      tasksByClient.get(t.client_id).push(t);
    }
    const projectsByClient = new Map();
    for (const p of projects) {
      if (!p.client_id) continue;
      if (!projectsByClient.has(p.client_id)) projectsByClient.set(p.client_id, []);
      projectsByClient.get(p.client_id).push(p);
    }
    els.clientsEmpty.hidden = clientsList.length > 0;
    emitHomeData("clients", { clients: clientsList, tasks, projects });
    const buildCard = (c) => {
      const card = document.createElement("button");
      card.type = "button";
      card.className = "client-card";
      const clientTasks = tasksByClient.get(c.id) || [];
      const openTaskCount = clientTasks.filter((t) => t.status !== "done").length;
      const tasksHtml = openTaskCount
        ? `<span class="client-card-tasks">${openTaskCount} משימות פתוחות</span>`
        : "";
      const clientProjects = projectsByClient.get(c.id) || [];
      const typesHtml = clientProjects.length
        ? `<div class="client-card-types">${clientProjects
            .map(
              (p) =>
                `<span class="project-type-chip project-type-chip--${p.type}">${PROJECT_TYPE_LABELS[p.type]}</span>`
            )
            .join("")}</div>`
        : "";
      // Health considers tasks linked directly to the client AND tasks
      // linked via one of the client's projects, same set the client modal
      // itself uses — a task filed under a project shouldn't be invisible
      // to the client's status just because it isn't tagged with client_id.
      const clientProjectIds = new Set(clientProjects.map((p) => p.id));
      const allClientTasks = tasks.filter(
        (t) => t.client_id === c.id || clientProjectIds.has(t.project_id)
      );
      const health = clientHealthStatus(allClientTasks);
      const healthTitles = {
        green: "בשליטה — אין משימות באיחור או קרובות מאוד",
        yellow: "יש משימה שמתקרבת לתאריך היעד",
        red: "יש משימה באיחור",
      };
      const healthDot = document.createElement("span");
      healthDot.className = `client-card-health client-card-health--${health}`;
      healthDot.title = healthTitles[health];
      card.appendChild(healthDot);

      const rest = document.createElement("div");
      rest.className = "client-card-body";
      rest.innerHTML = `
        ${clientAvatarHtml(c, "client-card-logo")}
        <div class="client-card-name">${escapeHtml(c.name)}</div>
        <div class="client-status-chips">${clientStatusChipsHtml(c)}</div>
        ${typesHtml}
        ${tasksHtml}
      `;
      card.appendChild(rest);
      card.addEventListener("click", () => openClientModal(c.id));

      // Quick "new task": opens the client file on the Trello tasks tab with
      // the new-task field focused (same Trello sync as the file itself).
      const wrap = document.createElement("div");
      wrap.className = "client-card-wrap";
      wrap.dataset.status = c.status || "active";
      const add = document.createElement("button");
      add.type = "button";
      add.className = "client-card-add";
      add.title = `משימה חדשה ל${c.name}`;
      add.setAttribute("aria-label", `משימה חדשה ל${c.name}`);
      add.innerHTML =
        '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg><span>משימה</span>';
      add.addEventListener("click", () => openClientModal(c.id, { tab: "tasks" }));
      wrap.append(card, add);
      return wrap;
    };
    els.clientsGrid.innerHTML = "";
    for (const c of clientsList) {
      els.clientsGrid.appendChild(buildCard(c));
    }
    applyClientsFilter();
  } catch {
    // not authenticated yet
  }
}

// Clients page status filter ("" = all). Hides cards, no refetch.
let clientsStatusFilter = "";
function applyClientsFilter() {
  for (const wrap of els.clientsGrid.children) {
    wrap.hidden = Boolean(clientsStatusFilter) && wrap.dataset.status !== clientsStatusFilter;
  }
}
document.getElementById("clients-filter")?.addEventListener("click", (event) => {
  const btn = event.target.closest("[data-client-filter]");
  if (!btn) return;
  clientsStatusFilter = btn.dataset.clientFilter;
  for (const b of event.currentTarget.querySelectorAll("[data-client-filter]")) {
    b.setAttribute("aria-pressed", String(b === btn));
  }
  applyClientsFilter();
});

function startOfDay(date) {
  const d = new Date(date);
  d.setHours(0, 0, 0, 0);
  return d;
}

function addDays(date, days) {
  const d = new Date(date);
  d.setDate(d.getDate() + days);
  return d;
}

// All-day events come back as a bare date ("2026-12-15") — they don't
// collide with anything, so conflict detection skips them.
function isTimedEvent(event) {
  return typeof event.start === "string" && event.start.includes("T");
}

// Pairs of timed events that overlap, earliest first.
function findCalendarConflicts(events) {
  const timed = events
    .filter(isTimedEvent)
    .map((e) => ({ event: e, start: new Date(e.start).getTime(), end: new Date(e.end).getTime() }))
    .sort((a, b) => a.start - b.start);
  const conflicts = [];
  for (let i = 0; i < timed.length; i++) {
    for (let j = i + 1; j < timed.length && timed[j].start < timed[i].end; j++) {
      if (timed[j].end > timed[i].start) conflicts.push([timed[i].event, timed[j].event]);
    }
  }
  return conflicts;
}

// "IDEA" when the title names a client (first word of the client's name) or
// IDEA itself; everything else is personal. Hebrew one-letter prefixes
// (ל/ב/ה/ו/מ/ש/כ) are allowed, so "לאלכס" still counts.
const EVENT_PREFIXES = "ולבהמשכ";
function calendarClientKeys(clients) {
  const keys = new Set(["idea"]);
  for (const c of clients || []) {
    const first = (c.name || "").split(/[\s\-–—]+/).find(Boolean);
    if (first && first.length >= 2) keys.add(first.toLowerCase());
  }
  return keys;
}
function classifyEvent(event, keys) {
  const tokens = (event.summary || "").toLowerCase().split(/[^\p{L}\p{N}']+/u).filter(Boolean);
  for (const token of tokens) {
    if (keys.has(token)) return "IDEA";
    if (token.length > 2 && EVENT_PREFIXES.includes(token[0]) && keys.has(token.slice(1))) return "IDEA";
  }
  return "אישי";
}

// Colour convention: yellow personal, purple IDEA, green clients. An event
// coloured in Google Calendar follows its colour (Banana/Tangerine,
// Grape/Lavender, Basil/Sage); an uncoloured one falls back to the name
// match above, where IDEA covers both IDEA and client meetings.
const EVENT_COLOR_KIND = { 5: "personal", 6: "personal", 3: "idea", 1: "idea", 10: "client", 2: "client" };
const EVENT_KIND_LABELS = { personal: "אישי", idea: "IDEA", client: "לקוח" };

function eventKind(event, keys) {
  const byColor = EVENT_COLOR_KIND[event.color_id];
  if (byColor) return byColor;
  return classifyEvent(event, keys) === "IDEA" ? "idea" : "personal";
}

function eventTag(event, keys) {
  const kind = eventKind(event, keys);
  const tag = document.createElement("span");
  tag.className = `calendar-item-tag calendar-item-tag--${kind}`;
  tag.textContent = EVENT_KIND_LABELS[kind];
  return tag;
}

let calendarKeys = new Set(["idea"]);
async function refreshCalendarKeys() {
  try {
    calendarKeys = calendarClientKeys(await apiFetch("/clients"));
  } catch {
    // keep the last known keys
  }
}

function renderCalendarConflicts(conflicts) {
  if (!conflicts.length) {
    els.calendarConflicts.hidden = true;
    return;
  }
  const title = document.createElement("div");
  title.className = "calendar-conflicts-title";
  title.textContent = `⚠ ${conflicts.length} התנגשויות ביומן ב־7 הימים הקרובים`;
  const list = document.createElement("ul");
  for (const [a, b] of conflicts) {
    const item = document.createElement("li");
    const day = new Date(a.start).toLocaleDateString("he-IL", { weekday: "short", day: "2-digit", month: "2-digit" });
    const time = (e) => new Date(e.start).toLocaleTimeString("he-IL", { hour: "2-digit", minute: "2-digit" });
    item.textContent = `${day}: ${a.summary} (${time(a)}) ↔ ${b.summary} (${time(b)})`;
    list.append(item);
  }
  els.calendarConflicts.replaceChildren(title, list);
  els.calendarConflicts.hidden = false;
}

async function loadCalendar() {
  try {
    const start = new Date();
    const listEnd = new Date(start.getTime() + 5 * 3600000);
    const weekEnd = addDays(start, 7);
    const [weekEvents] = await Promise.all([
      apiFetch(
        `/calendar/events?time_min=${encodeURIComponent(start.toISOString())}&time_max=${encodeURIComponent(weekEnd.toISOString())}`
      ),
      refreshCalendarKeys(),
    ]);
    const conflicts = findCalendarConflicts(weekEvents);
    renderCalendarConflicts(conflicts);
    emitHomeData("calendar", { events: weekEvents, conflicts, keys: calendarKeys });
    const conflicted = new Set(conflicts.flat().map((e) => e.id));
    const events = weekEvents.filter((e) => new Date(e.start) < listEnd);
    els.calendarList.innerHTML = "";
    els.calendarEmpty.hidden = events.length > 0;
    for (const event of events) {
      const row = document.createElement("div");
      row.className = "calendar-item";
      if (conflicted.has(event.id)) row.classList.add("calendar-item--conflict");
      const time = document.createElement("span");
      time.className = "calendar-item-time";
      time.textContent = formatEventTime(event.start, event.end);
      const summary = document.createElement("span");
      summary.className = "calendar-item-summary";
      summary.textContent = event.summary;
      const tag = eventTag(event, calendarKeys);
      row.classList.add(`calendar-item--${eventKind(event, calendarKeys)}`);
      const deleteBtn = document.createElement("button");
      deleteBtn.className = "icon-btn calendar-item-delete";
      deleteBtn.title = "מחק פגישה";
      deleteBtn.innerHTML =
        '<svg viewBox="0 0 24 24"><path d="M3 6h18M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2m3 0v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6h14z"/></svg>';
      deleteBtn.addEventListener("click", async () => {
        try {
          await apiFetch(`/calendar/events/${event.id}`, { method: "DELETE" });
          loadCalendar();
          loadDashboardSummary();
        } catch (err) {
          alert(err.message);
        }
      });
      row.appendChild(time);
      row.appendChild(summary);
      row.appendChild(tag);
      row.appendChild(deleteBtn);
      els.calendarList.appendChild(row);
    }
  } catch {
    // not authenticated yet
  }
}

function formatCurrency(amount, currency) {
  return `${amount.toLocaleString("he-IL", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ${currency}`;
}

async function loadCashFlow() {
  try {
    const snapshot = await apiFetch("/finance/cash-flow");
    if (!snapshot) {
      els.cashFlowCard.hidden = true;
      els.cashFlowEmpty.hidden = false;
      return;
    }
    els.cashFlowEmpty.hidden = true;
    els.cashFlowCard.hidden = false;
    els.cashFlowBalance.textContent = formatCurrency(snapshot.current_balance, "₪");
    els.cashFlowFixedExpenses.textContent = formatCurrency(snapshot.fixed_expenses_this_month, "₪");
    els.cashFlowDues.textContent = formatCurrency(snapshot.dues_this_month, "₪");
    els.cashFlowProjected.textContent = formatCurrency(snapshot.projected_end_of_month_balance, "₪");
  } catch {
    els.cashFlowCard.hidden = true;
    els.cashFlowEmpty.hidden = false;
  }
}

function formatShekel(amount) {
  if (amount === null || amount === undefined) return "—";
  return `${Math.round(amount).toLocaleString("he-IL")} ₪`;
}

function currentMonthKey() {
  const now = new Date();
  return `${String(now.getMonth() + 1).padStart(2, "0")}/${now.getFullYear()}`;
}

function monthSortKey(month) {
  const [mm, yyyy] = month.split("/");
  return Number(yyyy) * 100 + Number(mm);
}

function pickCurrentForecastMonth(months) {
  const todayKey = monthSortKey(currentMonthKey());
  const exact = months.find((m) => monthSortKey(m.month) === todayKey);
  if (exact) return exact;
  if (todayKey < monthSortKey(months[0].month)) return months[0];
  return months[months.length - 1];
}

function forecastStat(label, value, tone) {
  const stat = document.createElement("div");
  stat.className = tone ? `finance-stat finance-stat--${tone}` : "finance-stat";
  const labelEl = document.createElement("div");
  labelEl.className = "finance-stat-label";
  labelEl.textContent = label;
  const valueEl = document.createElement("div");
  valueEl.className = "finance-stat-value";
  valueEl.textContent = value;
  stat.append(labelEl, valueEl);
  return stat;
}

function toneFor(amount) {
  if (amount === null || amount === undefined) return "";
  return amount < 0 ? "expense" : "income";
}

const FORECAST_MONTHS_SHOWN = 3;
let forecastShowAllMonths = false;

els.forecastMonthsToggle.addEventListener("click", () => {
  forecastShowAllMonths = !forecastShowAllMonths;
  loadCashFlowForecast();
});

// Several triggers (startup, workspace refresh, minute poll, tab focus) can
// fire together; they share one request instead of racing each other.
let cashFlowForecastInFlight = null;
let cashFlowForecastShown = false;

function loadCashFlowForecast() {
  if (!cashFlowForecastInFlight) {
    cashFlowForecastInFlight = fetchAndRenderCashFlowForecast().finally(() => {
      cashFlowForecastInFlight = null;
    });
  }
  return cashFlowForecastInFlight;
}

function totalWithOwnerDraw(month) {
  if (month.total_payments === null && month.owner_draw === null) return null;
  return Math.abs(month.total_payments || 0) + Math.abs(month.owner_draw || 0);
}

async function fetchAndRenderCashFlowForecast() {
  try {
    const forecast = await apiFetch("/finance/cash-flow/forecast");
    if (!forecast || !forecast.months.length) {
      els.forecastBlock.hidden = true;
      emitHomeData("forecast", null);
      showCashPanelMessage("גיליון התזרים לא מוגדר, או שהטאב \"תזרים חודשי\" לא נמצא בו.");
      return;
    }
    const current = pickCurrentForecastMonth(forecast.months);
    const outlook = forecastOutlook(forecast.months, current);
    const next = forecast.months.find((m) => monthSortKey(m.month) > monthSortKey(current.month)) || null;

    els.forecastCurrentLabel.textContent = `החודש בתחזית: ${current.month}`;
    els.forecastCurrent.replaceChildren(
      forecastStat("יתרת פתיחה", formatShekel(current.opening_balance), toneFor(current.opening_balance)),
      forecastStat("תקבולים", formatShekel(current.total_receipts), "income"),
      forecastStat("תשלומים", formatShekel(current.total_payments), "expense"),
      // Owner draw sits below net flow in the sheet, so it isn't in "סה״כ תשלומים".
      forecastStat("הוצאות כולל שכר בעלים", formatShekel(totalWithOwnerDraw(current)), "expense"),
      forecastStat("יתרה צפויה בסוף החודש", formatShekel(current.projected_balance), toneFor(current.projected_balance)),
      forecastStat("הכנסה נדרשת לאיזון", formatShekel(current.breakeven_income)),
      ...(next
        ? [forecastStat(`יתרה צפויה בסוף ${next.month}`, formatShekel(next.projected_balance), toneFor(next.projected_balance))]
        : []),
    );

    // Past months are history, not forecast: the table starts at this month.
    const ahead = forecast.months.filter((m) => monthSortKey(m.month) >= monthSortKey(current.month));
    // Three months at a glance (this one + the next two); the rest on demand.
    const shown = forecastShowAllMonths ? ahead : ahead.slice(0, FORECAST_MONTHS_SHOWN);
    els.forecastMonthsToggle.hidden = ahead.length <= FORECAST_MONTHS_SHOWN;
    els.forecastMonthsToggle.textContent = forecastShowAllMonths
      ? "הצג 3 חודשים בלבד"
      : `הצג את כל ${ahead.length} החודשים`;
    els.forecastTableBody.replaceChildren(
      ...shown.map((m) => {
        const row = document.createElement("tr");
        if (m.month === current.month) row.classList.add("forecast-row--current");
        const cells = [
          [m.month, ""],
          [formatShekel(m.total_receipts), ""],
          [formatShekel(m.total_payments), ""],
          [formatShekel(m.net_flow), m.net_flow < 0 ? "negative" : ""],
          [formatShekel(m.owner_draw), ""],
          [formatShekel(m.projected_balance), m.projected_balance < 0 ? "negative" : ""],
          [formatShekel(m.breakeven_income), ""],
        ];
        for (const [text, tone] of cells) {
          const cell = document.createElement("td");
          cell.textContent = text;
          if (tone) cell.className = `forecast-cell--${tone}`;
          row.append(cell);
        }
        return row;
      }),
    );
    els.forecastBlock.hidden = false;
    renderCashPanel(forecast, current, outlook);
    emitHomeData("forecast", { forecast, current });
    cashFlowForecastShown = true;
  } catch (err) {
    // A momentary failure shouldn't wipe numbers that are already on screen:
    // keep them, say they may be out of date, and the next poll retries.
    if (cashFlowForecastShown) {
      els.cashPanelUpdated.textContent = "לא הצלחתי לרענן כרגע — מוצגים הנתונים האחרונים, ניסיון נוסף בעוד דקה";
      return;
    }
    els.forecastBlock.hidden = true;
    showCashPanelMessage(`לא הצלחתי לקרוא את גיליון התזרים: ${err.message}. אנסה שוב בעוד דקה.`);
  }
}

// ---- Daily cash flow: today + 14 days, from the "תזרים יומי" tab
// (charges) and "מעקב הכנסות" (client payments). Rides on the same refresh
// cadence as the monthly forecast.
let dailyCashInFlight = null;
let dailyCashShown = false;

function localIsoDate(d = new Date()) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

function formatDayLabel(isoDate) {
  const [y, m, d] = isoDate.split("-").map(Number);
  const date = new Date(y, m - 1, d);
  const weekday = date.toLocaleDateString("he-IL", { weekday: "short" });
  return `${weekday} ${d}.${m}`;
}

function signedShekel(amount) {
  const sign = amount > 0 ? "+" : "−";
  return `${sign}${Math.round(Math.abs(amount)).toLocaleString("he-IL")} ₪`;
}

function loadDailyCashFlow() {
  if (!dailyCashInFlight) {
    dailyCashInFlight = fetchAndRenderDailyCashFlow().finally(() => {
      dailyCashInFlight = null;
    });
  }
  return dailyCashInFlight;
}

async function fetchAndRenderDailyCashFlow() {
  try {
    const daily = await apiFetch(`/finance/cash-flow/daily?today=${localIsoDate()}`);
    if (!daily) {
      els.dailyCash.hidden = true;
      emitHomeData("daily", null);
      return;
    }
    renderDailyCashFlow(daily);
    emitHomeData("daily", daily);
    dailyCashShown = true;
  } catch (err) {
    if (dailyCashShown) {
      els.dailyCashUpdated.textContent = "לא הצלחתי לרענן כרגע — מוצגים הנתונים האחרונים";
      return;
    }
    els.dailyCash.hidden = false;
    els.dailyCashMessage.textContent = `לא הצלחתי לקרוא את התזרים היומי: ${err.message}`;
    els.dailyCashMessage.hidden = false;
  }
}

function renderDailyCashFlow(daily) {
  els.dailyCash.hidden = false;
  els.dailyCashMessage.hidden = true;
  const fetchedAt = new Date(daily.fetched_at).toLocaleTimeString("he-IL", { hour: "2-digit", minute: "2-digit" });
  els.dailyCashUpdated.textContent = daily.stale
    ? `נתונים מ־${fetchedAt} (הגיליון לא זמין כרגע)`
    : `עודכן מהגיליון ${fetchedAt}`;

  const [by, bm, bd] = daily.balance_date.split("-").map(Number);
  const summary = [
    cashPoint(
      "יתרה בתחילת היום",
      formatShekel(daily.opening_balance),
      daily.balance_entered
        ? `לפי יתרת הבנק מ־${bd}.${bm}.${by} + תנועות מאז`
        : "לא הוזנה יתרת בנק בטאב 'תזרים יומי'",
      daily.opening_balance < 0 ? "danger" : "good",
    ),
    cashPoint(
      "הכנסות צפויות מלקוחות",
      formatShekel(daily.expected_income),
      daily.overdue.length
        ? `כולל ${formatShekel(daily.overdue_total)} באיחור, שנספרו להיום`
        : "ב־14 הימים הקרובים, לפי 'מעקב הכנסות'",
      "good",
    ),
    cashPoint(
      "השפל בתקופה",
      formatShekel(daily.lowest_balance),
      daily.lowest_balance_day ? formatDayLabel(daily.lowest_balance_day) : "",
      daily.lowest_balance < 0 ? "danger" : "",
    ),
  ];
  els.dailyCashSummary.replaceChildren(...summary);

  if (daily.overdue.length) {
    const names = daily.overdue.map((e) => `${e.description} (${formatShekel(e.amount)})`).join(" · ");
    els.dailyCashOverdue.textContent = `באיחור — נספר ביתרה של היום, כדאי לגבות: ${formatShekel(daily.overdue_total)} — ${names}`;
    els.dailyCashOverdue.hidden = false;
  } else {
    els.dailyCashOverdue.hidden = true;
  }

  const rows = daily.days.map((d, index) => {
      const row = document.createElement("tr");
      if (index === 0) row.classList.add("forecast-row--current");
      if (!d.events.length) row.classList.add("daily-cash-row--quiet");

      const dayCell = document.createElement("td");
      dayCell.textContent = index === 0 ? `היום · ${formatDayLabel(d.day)}` : formatDayLabel(d.day);

      const eventsCell = document.createElement("td");
      eventsCell.className = "daily-cash-events";
      if (!d.events.length) {
        eventsCell.textContent = "—";
      } else {
        for (const e of d.events) {
          const line = document.createElement("div");
          line.className = e.amount > 0 ? "daily-cash-in" : "daily-cash-out";
          line.textContent = `${signedShekel(e.amount)} ${e.description}`;
          eventsCell.append(line);
        }
      }

      const balanceCell = document.createElement("td");
      balanceCell.textContent = formatShekel(d.closing_balance);
      if (d.closing_balance < 0) balanceCell.className = "forecast-cell--negative";

      row.append(dayCell, eventsCell, balanceCell);
      return row;
    });
  // Today + the next 3 days stay visible; the rest go in a drawer.
  els.dailyCashBody.replaceChildren(...rows.slice(0, DAILY_CASH_VISIBLE_DAYS));
  const more = rows.slice(DAILY_CASH_VISIBLE_DAYS);
  els.dailyCashMoreBody.replaceChildren(...more);
  els.dailyCashMoreLabel.textContent = `עוד ${more.length} ימים`;
  els.dailyCashMore.hidden = more.length === 0;
}
const DAILY_CASH_VISIBLE_DAYS = 4;

// Warnings look only from the current month forward — a month that already
// passed in the red isn't a warning anymore.
function forecastOutlook(months, current) {
  const ahead = months
    .filter((m) => monthSortKey(m.month) >= monthSortKey(current.month))
    .filter((m) => m.projected_balance !== null);
  const firstNegative = ahead.find((m) => m.projected_balance < 0) || null;
  const lowest = ahead.reduce((low, m) => (!low || m.projected_balance < low.projected_balance ? m : low), null);
  return { firstNegative, lowest };
}

function showCashPanelMessage(text) {
  els.cashPanelPoints.replaceChildren();
  els.cashPanelMessage.textContent = text;
  els.cashPanelMessage.hidden = false;
}

function cashPoint(label, value, note, tone) {
  const card = document.createElement("div");
  card.className = `cash-point${tone ? ` cash-point--${tone}` : ""}`;
  const labelEl = document.createElement("div");
  labelEl.className = "cash-point-label";
  labelEl.textContent = label;
  const valueEl = document.createElement("div");
  valueEl.className = "cash-point-value";
  valueEl.textContent = value;
  card.append(labelEl, valueEl);
  if (note) {
    const noteEl = document.createElement("div");
    noteEl.className = "cash-point-note";
    noteEl.textContent = note;
    card.append(noteEl);
  }
  return card;
}

// The 3 numbers that matter at a glance: where this month ends, when the
// account first goes negative, and how much must come in to break even.
function renderCashPanel(forecast, current, outlook) {
  els.cashPanelTitle.textContent = forecast.title;
  const fetchedAt = new Date(forecast.fetched_at).toLocaleTimeString("he-IL", { hour: "2-digit", minute: "2-digit" });
  els.cashPanelUpdated.textContent = forecast.stale
    ? `נתונים מ־${fetchedAt} (הגיליון לא זמין כרגע, מנסה שוב)`
    : `עודכן מהגיליון ${fetchedAt}`;
  els.cashPanelSheet.href = forecast.sheet_url || "#";
  els.cashPanelSheet.hidden = !forecast.sheet_url;

  const balance = current.projected_balance;
  els.cashPanelPoints.replaceChildren(
    cashPoint(
      `יתרה צפויה בסוף ${current.month}`,
      formatShekel(balance),
      balance !== null && balance < 0 ? "החודש נגמר במינוס" : "",
      balance !== null && balance < 0 ? "danger" : "good",
    ),
  );
  els.cashPanelMessage.hidden = true;
}

els.cashPanelDetails.addEventListener("click", () => {
  document.querySelector('.page-tab[data-nav="finance"]').click();
});

// Live data: the sheet is read fresh on every request (no server cache), so
// re-reading every minute and whenever the app regains focus keeps the panel
// in step with edits to the sheet.
const CASH_FLOW_REFRESH_MS = 60_000;
setInterval(() => {
  if (document.visibilityState === "visible") {
    loadCashFlowForecast();
    loadDailyCashFlow();
  }
}, CASH_FLOW_REFRESH_MS);
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") {
    loadCashFlowForecast();
    loadDailyCashFlow();
  }
});

function formatTrelloDue(isoDate) {
  const due = new Date(isoDate);
  return due.toLocaleDateString("he-IL", { day: "numeric", month: "numeric" });
}

function buildTrelloCard(card) {
  const cardEl = document.createElement("div");
  cardEl.className = "trello-card";

  const header = document.createElement("div");
  header.className = "trello-card-header";
  const title = document.createElement("a");
  title.className = "trello-card-title";
  title.href = card.url;
  title.target = "_blank";
  title.rel = "noopener";
  title.textContent = card.name;
  header.append(title);

  if (card.due) {
    const dueEl = document.createElement("span");
    const overdue = !card.due_complete && new Date(card.due) < new Date();
    dueEl.className = `trello-due${card.due_complete ? " trello-due--done" : overdue ? " trello-due--overdue" : ""}`;
    dueEl.textContent = formatTrelloDue(card.due);
    header.append(dueEl);
  }
  cardEl.append(header);

  if (card.labels.length) {
    const labels = document.createElement("div");
    labels.className = "trello-labels";
    for (const name of card.labels) {
      const label = document.createElement("span");
      label.className = "trello-label";
      label.textContent = name;
      labels.append(label);
    }
    cardEl.append(labels);
  }

  for (const checklist of card.checklists) {
    if (!checklist.items.length) continue;
    const done = checklist.items.filter((item) => item.complete).length;
    const details = document.createElement("details");
    details.className = "trello-checklist";
    const summary = document.createElement("summary");
    summary.textContent = `${checklist.name} · ${done}/${checklist.items.length}`;
    details.append(summary);
    const list = document.createElement("ul");
    for (const item of checklist.items) {
      const li = document.createElement("li");
      li.className = item.complete ? "trello-check trello-check--done" : "trello-check";
      li.textContent = item.name;
      list.append(li);
    }
    details.append(list);
    cardEl.append(details);
  }
  return cardEl;
}

let trelloBoardCache = null;

// ── Client ↔ Trello: a client's tasks are the checklists of its card in
// "לקוחות פעילים" (or, for IDEA itself, the cards of a whole list). The link
// is stored on the client as "card:<id>" / "list:<id>".

function findTrelloRef(board, ref) {
  if (!board || !ref) return null;
  const [kind, id] = ref.split(":");
  for (const lst of board.lists) {
    if (kind === "list" && lst.id === id) return { kind, list: lst };
    if (kind === "card") {
      const card = lst.cards.find((c) => c.id === id);
      if (card) return { kind, card };
    }
  }
  return null;
}

function suggestTrelloRef(board, clientName) {
  const name = (clientName || "").trim();
  if (!board || !name) return "";
  const list = board.lists.find((lst) => lst.name.includes(name));
  if (list) return `list:${list.id}`;
  const firstWord = name.split(/[\s\-–—]+/)[0];
  if (firstWord.length < 2) return "";
  for (const lst of board.lists) {
    const card = lst.cards.find((c) => c.name.trim().startsWith(firstWord));
    if (card) return `card:${card.id}`;
  }
  return "";
}

async function renderClientTrello(client) {
  const select = els.clientModalTrelloSelect;
  const box = els.clientModalTrello;
  box.replaceChildren();
  let board = trelloBoardCache;
  if (!board) {
    try {
      board = await apiFetch("/trello/board");
      trelloBoardCache = board;
    } catch {
      board = null;
    }
  }
  if (!board) {
    select.disabled = true;
    select.replaceChildren(new Option("טרלו לא זמין כרגע", ""));
    return;
  }

  let ref = client.trello_ref || "";
  if (!ref) {
    // First open: link the obvious match (same first name / list name).
    // The owner can change it from the dropdown.
    const suggested = suggestTrelloRef(board, client.name);
    if (suggested) {
      try {
        await apiFetch(`/clients/${client.id}`, {
          method: "PATCH",
          body: JSON.stringify({ trello_ref: suggested }),
        });
        ref = suggested;
        client.trello_ref = suggested;
      } catch {
        // keep unlinked
      }
    }
  }

  select.disabled = false;
  const options = [new Option("— לא מחובר —", "")];
  for (const lst of board.lists) {
    const group = document.createElement("optgroup");
    group.label = lst.name;
    group.append(new Option(`כל הרשימה "${lst.name}"`, `list:${lst.id}`));
    for (const card of lst.cards) group.append(new Option(card.name, `card:${card.id}`));
    options.push(group);
  }
  select.replaceChildren(...options);
  select.value = ref;
  select.onchange = async () => {
    try {
      await apiFetch(`/clients/${client.id}`, {
        method: "PATCH",
        body: JSON.stringify({ trello_ref: select.value }),
      });
      client.trello_ref = select.value;
      renderClientTrello(client);
    } catch (err) {
      alert(err.message);
    }
  };

  const found = findTrelloRef(board, ref);
  if (!ref) {
    box.innerHTML = '<div class="client-modal-list-empty">בחר למעלה את כרטיס הלקוח בטרלו.</div>';
  } else if (!found) {
    box.innerHTML =
      '<div class="client-modal-list-empty">הכרטיס לא נמצא בלוח (אולי הועבר לארכיון). בחר כרטיס אחר.</div>';
  } else if (found.kind === "card") {
    const cardEl = buildTrelloCard(found.card);
    cardEl.querySelectorAll("details").forEach((d) => (d.open = true));
    if (!found.card.checklists.some((c) => c.items.length)) {
      const empty = document.createElement("div");
      empty.className = "client-modal-list-empty";
      empty.textContent = "אין עדיין משימות בכרטיס הזה. הוסף משימה למטה.";
      cardEl.append(empty);
    }
    box.append(cardEl);
  } else {
    if (!found.list.cards.length) {
      box.innerHTML = '<div class="client-modal-list-empty">אין כרטיסים ברשימה הזאת.</div>';
    }
    for (const card of found.list.cards) box.append(buildTrelloCard(card));
  }
}

// New task for the client, straight into Trello: a checklist item on the
// linked card, or a new card when a whole list is linked.
els.clientModalTrelloTaskAdd.addEventListener("click", async () => {
  const name = els.clientModalTrelloTask.value.trim();
  const ref = els.clientModalTrelloSelect.value;
  if (!name) return;
  if (!ref) {
    alert("קודם בחר למעלה את כרטיס הלקוח בטרלו.");
    return;
  }
  els.clientModalTrelloTaskAdd.disabled = true;
  try {
    await apiFetch("/trello/tasks", { method: "POST", body: JSON.stringify({ ref, name, due_date: document.getElementById("client-modal-trello-task-date")?.value || null, client_name: els.clientModalName?.textContent?.trim() || null }) });
    els.clientModalTrelloTask.value = "";
    trelloBoardCache = null;
    await loadTrelloBoard();
    openClientModal(currentClientId);
  } catch (err) {
    alert(err.message);
  } finally {
    els.clientModalTrelloTaskAdd.disabled = false;
  }
});
els.clientModalTrelloTask.addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    els.clientModalTrelloTaskAdd.click();
  }
});

async function loadTrelloBoard() {
  try {
    const board = await apiFetch("/trello/board");
    trelloBoardCache = board;
    emitHomeData("trello", board);
    if (!board) {
      els.trelloBoard.replaceChildren();
      els.trelloEmpty.hidden = false;
      els.trelloBoardLink.hidden = true;
      return;
    }
    els.trelloEmpty.hidden = true;
    els.trelloBoardLink.href = board.url;
    els.trelloBoardLink.hidden = !board.url;
    els.trelloBoard.replaceChildren(
      ...board.lists.map((lst) => {
        const column = document.createElement("div");
        column.className = "trello-list";
        const heading = document.createElement("h3");
        heading.className = "trello-list-title";
        heading.textContent = `${lst.name} (${lst.cards.length})`;
        column.append(heading);
        if (!lst.cards.length) {
          const empty = document.createElement("div");
          empty.className = "empty-state empty-state--small";
          empty.textContent = "אין כרטיסים";
          column.append(empty);
        }
        for (const card of lst.cards) column.append(buildTrelloCard(card));
        return column;
      }),
    );
  } catch {
    trelloBoardCache = null;
    els.trelloBoard.replaceChildren();
    els.trelloEmpty.textContent = "לא הצלחתי לטעון את הלוח מטרלו כרגע. בודקת את החיבור…";
    els.trelloEmpty.hidden = false;
    els.trelloEmpty.textContent = await describeTrelloProblem();
  }
}

// Turns /trello/status into a plain-Hebrew explanation of what's wrong.
async function describeTrelloProblem() {
  let s;
  try {
    s = await apiFetch("/trello/status");
  } catch {
    return "לא הצלחתי לטעון את הלוח מטרלו כרגע.";
  }
  if (!s.configured) return "טרלו עדיין לא מחובר: הסודות idea-os-trello-api-key / idea-os-trello-token לא נמצאו.";
  const shape =
    `מפתח: ${s.key_length} תווים${s.key_is_hex ? "" : " (לא נראה כמו API key)"} · ` +
    `טוקן: ${s.token_length} תווים${s.token_starts_with_atta ? ", מתחיל ב־ATTA" : ", לא מתחיל ב־ATTA"}` +
    (s.has_suspicious_chars ? " · יש רווח/גרש/תו לא תקין באחד הערכים" : "");
  if (s.member_status === 401) {
    return `טרלו דחה את המפתח או הטוקן (401). ${shape}. ` +
      "API key תקין הוא 32 תווים; טוקן תקין מתחיל ב־ATTA. אחרי תיקון הסוד המערכת תנסה שוב תוך דקה.";
  }
  if (s.member_status === 200 && s.board_status !== 200) {
    return `המפתח והטוקן תקינים, אבל אין גישה ללוח (${s.board_status}). ${shape}.`;
  }
  if (s.member_status === 200 && s.board_status === 200) {
    return "החיבור לטרלו תקין — נסה \"רענון\".";
  }
  return `בעיה בחיבור לטרלו (${s.member_status}). ${shape}.`;
}

els.trelloRefreshBtn.addEventListener("click", loadTrelloBoard);

// Compact by default (titles + due dates only; a client's checklists live in
// its client window). "הרחב" shows the full board; the choice is remembered.
const TRELLO_EXPANDED_STORAGE_KEY = "idea_os_trello_expanded";
function applyTrelloSize(expanded) {
  els.trelloBoard.classList.toggle("trello-board--compact", !expanded);
  els.trelloSizeBtn.textContent = expanded ? "מזער" : "הרחב";
}
applyTrelloSize(localStorage.getItem(TRELLO_EXPANDED_STORAGE_KEY) === "true");
els.trelloSizeBtn.addEventListener("click", () => {
  const expanded = els.trelloBoard.classList.contains("trello-board--compact");
  localStorage.setItem(TRELLO_EXPANDED_STORAGE_KEY, String(expanded));
  applyTrelloSize(expanded);
});

function formatEventTime(startIso, endIso) {
  const start = new Date(startIso);
  const end = new Date(endIso);
  const dateStr = start.toLocaleDateString("he-IL", { day: "2-digit", month: "2-digit" });
  const startStr = start.toLocaleTimeString("he-IL", { hour: "2-digit", minute: "2-digit" });
  const endStr = end.toLocaleTimeString("he-IL", { hour: "2-digit", minute: "2-digit" });
  return `${dateStr}, ${startStr}–${endStr}`;
}

const WEEKDAY_LABELS = ["ראשון", "שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת"];

let currentMonthDate = new Date();

function toLocalDateInputValue(date) {
  const yyyy = date.getFullYear();
  const mm = String(date.getMonth() + 1).padStart(2, "0");
  const dd = String(date.getDate()).padStart(2, "0");
  return `${yyyy}-${mm}-${dd}T09:00`;
}

async function renderMonthView() {
  const year = currentMonthDate.getFullYear();
  const month = currentMonthDate.getMonth();
  els.monthViewTitle.textContent = currentMonthDate.toLocaleDateString("he-IL", {
    year: "numeric",
    month: "long",
  });

  const firstOfMonth = new Date(year, month, 1);
  const gridStart = addDays(firstOfMonth, -firstOfMonth.getDay());
  const lastOfMonth = new Date(year, month + 1, 0);
  const gridEnd = addDays(lastOfMonth, 6 - lastOfMonth.getDay() + 1);

  let events = [];
  try {
    events = await apiFetch(
      `/calendar/events?time_min=${encodeURIComponent(gridStart.toISOString())}&time_max=${encodeURIComponent(gridEnd.toISOString())}`
    );
  } catch {
    // not authenticated yet
  }

  const eventsByDay = {};
  for (const event of events) {
    const key = startOfDay(new Date(event.start)).toDateString();
    (eventsByDay[key] = eventsByDay[key] || []).push(event);
  }

  els.monthGrid.innerHTML = "";
  for (const label of WEEKDAY_LABELS) {
    const header = document.createElement("div");
    header.className = "month-weekday";
    header.textContent = label;
    els.monthGrid.appendChild(header);
  }

  const today = startOfDay(new Date()).toDateString();
  let cursor = gridStart;
  while (cursor <= gridEnd) {
    const cell = document.createElement("div");
    const isOutside = cursor.getMonth() !== month;
    cell.className = "month-day-cell";
    if (isOutside) cell.classList.add("month-day-cell--outside");
    if (cursor.toDateString() === today) cell.classList.add("month-day-cell--today");

    const dayNumber = document.createElement("div");
    dayNumber.className = "month-day-number";
    dayNumber.textContent = cursor.getDate();
    cell.appendChild(dayNumber);

    const dayEvents = eventsByDay[cursor.toDateString()] || [];
    const shown = dayEvents.slice(0, 3);
    for (const event of shown) {
      const eventEl = document.createElement("div");
      eventEl.className = "month-day-event";
      eventEl.classList.add(`month-day-event--${eventKind(event, calendarKeys)}`);
      eventEl.textContent = event.summary;
      cell.appendChild(eventEl);
    }
    if (dayEvents.length > shown.length) {
      const more = document.createElement("div");
      more.className = "month-day-more";
      more.textContent = `+${dayEvents.length - shown.length} נוספות`;
      cell.appendChild(more);
    }

    const cellDate = new Date(cursor);
    cell.addEventListener("click", () => {
      els.calendarMonthModal.hidden = true;
      els.newEventModal.hidden = false;
      els.newEventSummary.value = "";
      els.newEventStart.value = toLocalDateInputValue(cellDate);
      els.newEventEnd.value = toLocalDateInputValue(cellDate);
      els.newEventDescription.value = "";
      els.newEventSummary.focus();
    });

    els.monthGrid.appendChild(cell);
    cursor = addDays(cursor, 1);
  }
}

els.showMonthBtn.addEventListener("click", () => {
  currentMonthDate = new Date();
  els.calendarMonthModal.hidden = false;
  renderMonthView();
});
els.monthViewClose.addEventListener("click", () => {
  els.calendarMonthModal.hidden = true;
});
els.monthPrevBtn.addEventListener("click", () => {
  currentMonthDate = new Date(currentMonthDate.getFullYear(), currentMonthDate.getMonth() - 1, 1);
  renderMonthView();
});
els.monthNextBtn.addEventListener("click", () => {
  currentMonthDate = new Date(currentMonthDate.getFullYear(), currentMonthDate.getMonth() + 1, 1);
  renderMonthView();
});

function toggleNotificationsPanel(forceOpen) {
  const shouldOpen = forceOpen ?? els.notificationsPanel.hidden;
  els.notificationsPanel.hidden = !shouldOpen;
}

els.notificationsBtn.addEventListener("click", (event) => {
  event.stopPropagation();
  toggleNotificationsPanel();
});
document.addEventListener("click", (event) => {
  if (!els.notificationsWrap.contains(event.target)) {
    toggleNotificationsPanel(false);
  }
});
els.notificationsMarkAll.addEventListener("click", async () => {
  try {
    await apiFetch("/notifications/read-all", { method: "POST" });
    loadNotifications();
  } catch (err) {
    alert(err.message);
  }
});

async function loadNotifications() {
  try {
    const notifications = await apiFetch("/notifications");
    els.notificationsBadge.hidden = notifications.length === 0;
    els.notificationsBadge.textContent = notifications.length;
    els.notificationsList.innerHTML = "";
    els.notificationsEmpty.hidden = notifications.length > 0;
    for (const n of notifications) {
      const item = document.createElement("div");
      item.className = "notification-item";
      item.innerHTML = `
        <div class="notification-title">${escapeHtml(n.title)}</div>
        <div class="notification-body">${escapeHtml(n.body)}</div>
        <div class="notification-time">${relativeTime(n.created_at)}</div>
      `;
      item.addEventListener("click", async () => {
        try {
          await apiFetch(`/notifications/${n.id}/read`, { method: "PATCH" });
          loadNotifications();
        } catch (err) {
          alert(err.message);
        }
      });
      els.notificationsList.appendChild(item);
    }
  } catch {
    // not authenticated yet
  }
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

let myDayGoalsCache = [];
let myDayPlanCache = null;
let myDayPickerSlots = null;
let pendingUrgentTaskId = null;
let activeFocusSession = null;
let focusCurrentTask = null;
let focusDeadlineMs = null;
let focusTickInterval = null;

async function loadGoals() {
  try {
    myDayGoalsCache = await apiFetch("/my-day/goals");
  } catch {
    myDayGoalsCache = [];
  }
  renderGoalsList();
}

function renderGoalsList() {
  if (!els.myDayGoalsList) return;
  for (const goal of myDayGoalsCache) {
    const row = document.createElement("div");
    row.className = "my-day-goal-row";
    const name = document.createElement("span");
    name.textContent = goal.name;
    row.appendChild(name);
    const deleteBtn = document.createElement("button");
    deleteBtn.type = "button";
    deleteBtn.className = "task-delete-btn";
    deleteBtn.textContent = "✕";
    deleteBtn.addEventListener("click", async () => {
      if (!confirm(`למחוק את היעד "${goal.name}"?`)) return;
      try {
        await apiFetch(`/my-day/goals/${goal.id}`, { method: "DELETE" });
        await loadGoals();
      } catch (err) {
        alert(err.message);
      }
    });
    row.appendChild(deleteBtn);
    els.myDayGoalsList.appendChild(row);
  }
}

els.myDayGoalAdd?.addEventListener("click", async () => {
  const name = els.myDayGoalInput.value.trim();
  if (!name) return;
  try {
    await apiFetch("/my-day/goals", { method: "POST", body: JSON.stringify({ name }) });
    els.myDayGoalInput.value = "";
    await loadGoals();
  } catch (err) {
    alert(err.message);
  }
});

const TRELLO_PICK_PREFIX = "trello:";

// My Day picks come from the Trello board (the single source of truth for
// tasks), grouped by list. Picking a card creates/refreshes its mirrored
// local task on save. Falls back to the internal task list only when the
// board can't be loaded, so My Day never becomes unusable.
function fillTaskPickOptions(select, selectedTaskId) {
  const placeholder = new Option("בחר משימה...", "");
  select.replaceChildren(placeholder);
  const selectedTask = currentTasks.find((t) => t.id === selectedTaskId);

  if (trelloBoardCache && trelloBoardCache.lists.length) {
    for (const lst of trelloBoardCache.lists) {
      if (!lst.cards.length) continue;
      const group = document.createElement("optgroup");
      group.label = lst.name;
      for (const card of lst.cards) {
        const option = new Option(card.name, `${TRELLO_PICK_PREFIX}${card.id}`);
        option.selected = Boolean(selectedTask && selectedTask.trello_card_id === card.id);
        group.append(option);
      }
      select.append(group);
    }
    // Keep an already-chosen task selectable even if it isn't a card on the
    // board (an older internal task, or a card archived since).
    const stillOnBoard = trelloBoardCache.lists.some((lst) =>
      lst.cards.some((card) => selectedTask && card.id === selectedTask.trello_card_id),
    );
    if (selectedTask && !stillOnBoard) {
      const option = new Option(selectedTask.title, selectedTask.id);
      option.selected = true;
      select.append(option);
    }
    return;
  }

  for (const task of currentTasks.filter((t) => t.status !== "done")) {
    const option = new Option(task.title, task.id);
    option.selected = task.id === selectedTaskId;
    select.append(option);
  }
}

async function resolvePickTaskId(value) {
  if (!value.startsWith(TRELLO_PICK_PREFIX)) return value;
  const cardId = value.slice(TRELLO_PICK_PREFIX.length);
  const task = await apiFetch(`/my-day/trello-cards/${encodeURIComponent(cardId)}/task`, {
    method: "POST",
  });
  return task.id;
}

function buildTaskPickSlot(label, selectedTaskId) {
  const wrapper = document.createElement("div");
  wrapper.className = "my-day-slot-card";

  if (label) {
    const heading = document.createElement("div");
    heading.className = "my-day-slot-heading";
    heading.textContent = label;
    wrapper.appendChild(heading);
  }

  const taskSelect = document.createElement("select");
  taskSelect.className = "my-day-slot-field";
  fillTaskPickOptions(taskSelect, selectedTaskId);
  wrapper.appendChild(taskSelect);

  const deliverable = document.createElement("textarea");
  deliverable.className = "my-day-slot-field";
  deliverable.rows = 2;
  deliverable.placeholder = "תוצר סופי — איך ייראה שהמשימה בוצעה?";
  wrapper.appendChild(deliverable);

  const nextStep = document.createElement("textarea");
  nextStep.className = "my-day-slot-field";
  nextStep.rows = 2;
  nextStep.placeholder = "הצעד הראשון הקטן ביותר — למשל \"לפתוח את הקובץ ולכתוב שורה אחת\"";
  wrapper.appendChild(nextStep);

  const minutes = document.createElement("input");
  minutes.type = "number";
  minutes.min = "1";
  minutes.className = "my-day-slot-field";
  minutes.placeholder = "משך משוער (דקות)";
  minutes.value = "30";
  wrapper.appendChild(minutes);

  const importance = document.createElement("select");
  importance.className = "my-day-slot-field";
  importance.innerHTML = `
    <option value="high">חשיבות גבוהה</option>
    <option value="medium">חשיבות בינונית</option>
    <option value="low">חשיבות נמוכה</option>
  `;
  wrapper.appendChild(importance);

  const goalSelect = document.createElement("select");
  goalSelect.className = "my-day-slot-field";
  goalSelect.innerHTML =
    '<option value="">ללא יעד עסקי</option>' +
    myDayGoalsCache.map((g) => `<option value="${g.id}">${escapeHtml(g.name)}</option>`).join("");
  wrapper.appendChild(goalSelect);

  return { wrapper, taskSelect, deliverable, nextStep, minutes, importance, goalSelect };
}

function renderDailyTaskPicker(plan) {
  els.myDayPicker.innerHTML = "";
  const main = buildTaskPickSlot("המשימה המרכזית (חובה לסיים)", plan.main_task_id);
  const secondary1 = buildTaskPickSlot("משימה נוספת 1", plan.secondary_task_id_1);
  const secondary2 = buildTaskPickSlot("משימה נוספת 2", plan.secondary_task_id_2);
  els.myDayPicker.appendChild(main.wrapper);
  els.myDayPicker.appendChild(secondary1.wrapper);
  els.myDayPicker.appendChild(secondary2.wrapper);
  myDayPickerSlots = { main, secondary: [secondary1, secondary2] };
}

async function buildDailyPickPayload(slot) {
  return {
    task_id: await resolvePickTaskId(slot.taskSelect.value),
    deliverable: slot.deliverable.value.trim() || "בוצע",
    estimated_minutes: Number(slot.minutes.value) || 30,
    importance: slot.importance.value,
    goal_id: slot.goalSelect.value || null,
    next_step: slot.nextStep.value.trim(),
  };
}

function assertSlotHasNextStep(slot, label) {
  if (!slot.nextStep.value.trim()) {
    throw new Error(`צריך להגדיר צעד ראשון קטן ל${label}.`);
  }
}

async function saveDailyTaskSelection() {
  if (!myDayPickerSlots) throw new Error("אין בחירה להצגה.");
  const { main, secondary } = myDayPickerSlots;
  if (!main.taskSelect.value) {
    throw new Error("צריך לבחור משימה מרכזית.");
  }
  assertSlotHasNextStep(main, "משימה המרכזית");
  const usedSecondary = secondary.filter((s) => s.taskSelect.value);
  usedSecondary.forEach((s) => assertSlotHasNextStep(s, "משימה נוספת"));

  const mainPick = await buildDailyPickPayload(main);
  const secondaryPicks = await Promise.all(usedSecondary.map(buildDailyPickPayload));
  return apiFetch("/my-day/plan/today/select", {
    method: "POST",
    body: JSON.stringify({ main: mainPick, secondary: secondaryPicks }),
  });
}


function renderMyDayPlanView(plan) { myDayPlanCache = plan; }

function renderLockedTasks(plan) {
  els.myDayLockedTasks.innerHTML = "";
  const taskById = new Map(currentTasks.map((t) => [t.id, t]));
  const slots = [
    { id: plan.main_task_id, label: "משימה מרכזית" },
    { id: plan.secondary_task_id_1, label: "משימה נוספת" },
    { id: plan.secondary_task_id_2, label: "משימה נוספת" },
  ].filter((s) => s.id);

  for (const slot of slots) {
    const task = taskById.get(slot.id);
    if (!task) continue;
    const card = document.createElement("div");
    card.className = "my-day-slot-card";
    const heading = document.createElement("div");
    heading.className = "my-day-slot-heading";
    heading.textContent = `${slot.label}${task.status === "done" ? " — הושלם ✔" : ""}`;
    card.appendChild(heading);
    const title = document.createElement("div");
    title.className = "my-day-locked-task-title";
    title.textContent = task.title;
    card.appendChild(title);
    if (task.deliverable) {
      const deliverable = document.createElement("div");
      deliverable.className = "my-day-locked-task-deliverable";
      deliverable.textContent = task.deliverable;
      card.appendChild(deliverable);
    }
    if (task.status !== "done") {
      const focusBtn = document.createElement("button");
      focusBtn.type = "button";
      focusBtn.className = "btn btn--primary";
      focusBtn.textContent = "כניסה ל-Focus";
      focusBtn.addEventListener("click", () => enterFocusMode(task.id));
      card.appendChild(focusBtn);
    }
    els.myDayLockedTasks.appendChild(card);
  }
}

els.myDayInboxAdd.addEventListener("click", async () => {
  const title = els.myDayInboxInput.value.trim();
  if (!title) return;
  try {
    const task = await apiFetch("/my-day/inbox", {
      method: "POST",
      body: JSON.stringify({ title, due_date: els.myDayInboxDue?.value || null }),
    });
    els.myDayInboxInput.value = "";
    if (els.myDayInboxDue) els.myDayInboxDue.value = "";
    const isUrgent = els.myDayInboxUrgent.checked;
    els.myDayInboxUrgent.checked = false;
    await loadTasks();
    if (isUrgent && myDayPlanCache && myDayPlanCache.is_locked) {
      openUrgentSwapModal(task.id);
    } else {
      await refreshMyDay();
    }
  } catch (err) {
    alert(err.message);
  }
});

function openUrgentSwapModal(newTaskId) {
  pendingUrgentTaskId = newTaskId;
  const slots = [
    { id: myDayPlanCache.main_task_id, label: "משימה מרכזית" },
    { id: myDayPlanCache.secondary_task_id_1, label: "משימה נוספת 1" },
    { id: myDayPlanCache.secondary_task_id_2, label: "משימה נוספת 2" },
  ].filter((s) => s.id);
  const taskNameById = new Map(currentTasks.map((t) => [t.id, t.title]));
  els.urgentSwapBumpedSelect.innerHTML = slots
    .map(
      (s) =>
        `<option value="${s.id}">${escapeHtml(s.label)}: ${escapeHtml(taskNameById.get(s.id) || "")}</option>`
    )
    .join("");
  els.urgentSwapDeliverable.value = "";
  els.urgentSwapNextStep.value = "";
  els.urgentSwapMinutes.value = "30";
  els.urgentSwapImportance.value = "high";
  els.urgentSwapGoal.innerHTML =
    '<option value="">ללא יעד</option>' +
    myDayGoalsCache.map((g) => `<option value="${g.id}">${escapeHtml(g.name)}</option>`).join("");
  els.urgentSwapModal.hidden = false;
}

els.urgentSwapCancel.addEventListener("click", () => {
  els.urgentSwapModal.hidden = true;
  pendingUrgentTaskId = null;
});

els.urgentSwapSave.addEventListener("click", async () => {
  if (!pendingUrgentTaskId) return;
  const bumpedTaskId = els.urgentSwapBumpedSelect.value;
  if (!bumpedTaskId) {
    alert("צריך לבחור משימה לדחות.");
    return;
  }
  if (!els.urgentSwapNextStep.value.trim()) {
    alert("צריך להגדיר צעד ראשון קטן למשימה הדחופה.");
    return;
  }
  try {
    const plan = await apiFetch("/my-day/plan/today/swap", {
      method: "POST",
      body: JSON.stringify({
        bumped_task_id: bumpedTaskId,
        pick: {
          task_id: pendingUrgentTaskId,
          deliverable: els.urgentSwapDeliverable.value.trim() || "בוצע",
          estimated_minutes: Number(els.urgentSwapMinutes.value) || 30,
          importance: els.urgentSwapImportance.value,
          goal_id: els.urgentSwapGoal.value || null,
          next_step: els.urgentSwapNextStep.value.trim(),
        },
      }),
    });
    els.urgentSwapModal.hidden = true;
    pendingUrgentTaskId = null;
    await loadTasks();
    renderMyDayPlanView(plan);
    emitHomeData("my-day", { plan, tasks: currentTasks });
  } catch (err) {
    alert(err.message);
  }
});

async function refreshMyDay() {
  await Promise.all([loadTasks(), loadTrelloBoard()]);
  await loadGoals();
  try {
    const plan = await apiFetch("/my-day/plan/today");
    renderMyDayPlanView(plan);
    emitHomeData("my-day", { plan, tasks: currentTasks });
  } catch (err) {
    alert(err.message);
  }
}

async function enterFocusMode(taskId) {
  try {
    const session = await apiFetch("/my-day/focus/start", {
      method: "POST",
      body: JSON.stringify({ task_id: taskId }),
    });
    startFocusUI(session);
  } catch (err) {
    alert(err.message);
  }
}

function startFocusUI(session) {
  activeFocusSession = session;
  focusCurrentTask = currentTasks.find((t) => t.id === session.task_id) || null;
  setAppMode("focus");
  renderFocusScreen(session, focusCurrentTask);
}

function renderFocusScreen(session, task) {
  els.focusTaskTitle.textContent = task ? task.title : "";
  els.focusDeliverable.textContent = task && task.deliverable ? task.deliverable : "";
  els.focusNextStepInput.value = (task && task.next_step) || "";
  els.focusTimer.classList.remove("focus-timer--expired");

  const durationMinutes = (task && task.estimated_minutes) || 30;
  focusDeadlineMs = new Date(session.started_at).getTime() + durationMinutes * 60000;
  tickFocusTimer();
  if (focusTickInterval) clearInterval(focusTickInterval);
  focusTickInterval = setInterval(tickFocusTimer, 1000);
}

function tickFocusTimer() {
  if (focusDeadlineMs === null) return;
  const remaining = focusDeadlineMs - Date.now();
  els.focusTimer.textContent = formatCountdown(remaining);
  if (remaining <= 0 && !els.focusTimer.classList.contains("focus-timer--expired")) {
    els.focusTimer.classList.add("focus-timer--expired");
    playTimerExpiredSound();
    showTimerExpiredNotification(focusCurrentTask ? focusCurrentTask.title : "");
  }
}

function stopFocusTimerLoop() {
  if (focusTickInterval) {
    clearInterval(focusTickInterval);
    focusTickInterval = null;
  }
  focusDeadlineMs = null;
}

els.focusNextStepInput.addEventListener("change", async () => {
  if (!focusCurrentTask) return;
  try {
    await apiFetch(`/my-day/tasks/${focusCurrentTask.id}/next-step`, {
      method: "PATCH",
      body: JSON.stringify({ next_step: els.focusNextStepInput.value.trim() || null }),
    });
  } catch (err) {
    alert(err.message);
  }
});

async function endFocusSession(exitReason, stuckReason) {
  if (!activeFocusSession) return;
  try {
    await apiFetch(`/my-day/focus/${activeFocusSession.id}/end`, {
      method: "POST",
      body: JSON.stringify({ exit_reason: exitReason, stuck_reason: stuckReason || null }),
    });
    stopFocusTimerLoop();
    activeFocusSession = null;
    focusCurrentTask = null;
    setAppMode("my-day");
    setNavActive("my-day");
    await refreshMyDay();
  } catch (err) {
    alert(err.message);
  }
}

els.focusDoneBtn.addEventListener("click", () => endFocusSession("done", null));
els.focusBreakBtn.addEventListener("click", () => endFocusSession("break", null));

els.focusStuckBtn.addEventListener("click", () => {
  els.stuckReasonModal.hidden = false;
});

els.stuckReasonCancel.addEventListener("click", () => {
  els.stuckReasonModal.hidden = true;
});

document.querySelectorAll(".stuck-reason-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    els.stuckReasonModal.hidden = true;
    endFocusSession("stuck", btn.dataset.reason);
  });
});

async function checkForActiveFocusSessionOnLoad() {
  try {
    const session = await apiFetch("/my-day/focus/active");
    if (session) {
      await loadTasks();
      startFocusUI(session);
      return true;
    }
  } catch {
    // not authenticated yet
  }
  return false;
}

async function autoStartLockedMainTaskOnLoad() {
  try {
    const plan = await apiFetch("/my-day/plan/today");
    if (!plan.is_locked || !plan.main_task_id) return;
    await loadTasks();
    const mainTask = currentTasks.find((t) => t.id === plan.main_task_id);
    if (!mainTask || mainTask.status === "done") return;
    const session = await apiFetch("/my-day/focus/start", {
      method: "POST",
      body: JSON.stringify({ task_id: plan.main_task_id }),
    });
    startFocusUI(session);
  } catch {
    // no locked plan yet, not authenticated, or a race with another session —
    // fail silently into the normal dashboard, this is an unprompted auto-action.
  }
}

els.myDaySummaryBtn?.addEventListener("click", async () => {
  try {
    const summary = await apiFetch("/my-day/plan/today/summary");
    renderMyDaySummary(summary);
  } catch (err) {
    alert(err.message);
  }
});

function renderMyDaySummary(summary) {
  const el = els.myDaySummaryContent;
  el.hidden = false;
  const stuckLabels = {
    unclear: "לא ברור מה לעשות",
    too_big: "המשימה גדולה מדי",
    blocked: "חסר מידע או אדם אחר",
    distracted: "הוסחתי",
  };
  const stuckEntries = Object.entries(summary.stuck_reason_counts || {});
  el.innerHTML = `
    <div class="eod-summary-card">
      <div class="eod-stat-row"><strong>המשימה המרכזית הושלמה:</strong> ${summary.main_task_completed ? "כן ✔" : "לא"}</div>
      <div class="eod-stat-row"><strong>הושלם:</strong> ${summary.completed_tasks.length ? summary.completed_tasks.map(escapeHtml).join(", ") : "—"}</div>
      <div class="eod-stat-row"><strong>לא הושלם:</strong> ${summary.incomplete_tasks.length ? summary.incomplete_tasks.map(escapeHtml).join(", ") : "—"}</div>
      <div class="eod-stat-row"><strong>מה הפריע:</strong> ${stuckEntries.length ? stuckEntries.map(([k, v]) => `${escapeHtml(stuckLabels[k] || k)} (${v})`).join(", ") : "—"}</div>
      <div class="eod-stat-row"><strong>משימות דחופות שנכנסו:</strong> ${summary.swap_count}</div>
      <div class="eod-stat-row">
        <strong>המשימה הראשונה למחר — נועלים עכשיו, כדי שמחר לא תצטרך להחליט כלום:</strong>
      </div>
      <div id="eod-first-task-slot"></div>
      <button type="button" id="eod-first-task-save" class="btn btn--primary btn--small">לנעול את המשימה הראשונה למחר</button>
    </div>
  `;

  const slotContainer = document.getElementById("eod-first-task-slot");
  const slot = buildTaskPickSlot("", summary.carry_over_task_id);
  slotContainer.appendChild(slot.wrapper);

  document.getElementById("eod-first-task-save").addEventListener("click", async () => {
    if (!slot.taskSelect.value) {
      alert("צריך לבחור משימה.");
      return;
    }
    try {
      assertSlotHasNextStep(slot, "משימה הראשונה למחר");
    } catch (err) {
      alert(err.message);
      return;
    }
    try {
      await apiFetch("/my-day/plan/tomorrow/first-task", {
        method: "POST",
        body: JSON.stringify(await buildDailyPickPayload(slot)),
      });
      alert("המשימה הראשונה למחר ננעלה. כשתפתח את האפליקציה מחר, היא תיפתח ישר אליה.");
    } catch (err) {
      alert(err.message);
    }
  });
}

function refreshWorkspace() {
  loadDashboardSummary();
  loadTasks();
  loadTrelloBoard();
  loadCashFlowForecast();
  loadDailyCashFlow();
  loadClients();
  loadCalendar();
  loadNotifications();
}

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {
      // Non-fatal — the app works fine without it, just without an install prompt.
    });
  });
}

let deferredInstallPrompt = null;

window.addEventListener("beforeinstallprompt", (event) => {
  event.preventDefault();
  deferredInstallPrompt = event;
  els.installAppBtn.hidden = false;
});

els.installAppBtn.addEventListener("click", async () => {
  if (!deferredInstallPrompt) return;
  deferredInstallPrompt.prompt();
  await deferredInstallPrompt.userChoice;
  deferredInstallPrompt = null;
  els.installAppBtn.hidden = true;
});

window.addEventListener("appinstalled", () => {
  els.installAppBtn.hidden = true;
  deferredInstallPrompt = null;
});

function renderPageDate() {
  const now = new Date();
  const gregorian = now.toLocaleDateString("he-IL", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  let hebrew = "";
  try {
    hebrew = now.toLocaleDateString("he-IL-u-ca-hebrew", { day: "numeric", month: "long" });
  } catch {
    hebrew = "";
  }
  document.getElementById("page-date").textContent = hebrew ? `${gregorian} · ${hebrew}` : gregorian;
}

// Desktop sidebar: collapse to icons, and remember the choice.
const SIDEBAR_COLLAPSED_KEY = "idea-os.sidebar-collapsed";
function applySidebarCollapsed(collapsed) {
  els.shell.classList.toggle("sidebar-collapsed", collapsed);
  const btn = document.getElementById("sidebar-collapse-btn");
  btn.setAttribute("aria-expanded", String(!collapsed));
  btn.setAttribute("aria-label", collapsed ? "הרחבת התפריט" : "כיווץ התפריט");
}
document.getElementById("sidebar-collapse-btn").addEventListener("click", () => {
  const collapsed = !els.shell.classList.contains("sidebar-collapsed");
  applySidebarCollapsed(collapsed);
  try {
    localStorage.setItem(SIDEBAR_COLLAPSED_KEY, collapsed ? "1" : "0");
  } catch {
    // Private mode: the choice just isn't remembered.
  }
});
try {
  applySidebarCollapsed(localStorage.getItem(SIDEBAR_COLLAPSED_KEY) === "1");
} catch {
  applySidebarCollapsed(false);
}

(async function init() {
  renderPageDate();
  showDashboardPage("home");
  setNavActive("home");
  await checkAuth();
  refreshWorkspace();
  refreshMyDay();
  setInterval(tickTaskTimers, 1000);
  const resumedActiveSession = await checkForActiveFocusSessionOnLoad();
  if (!resumedActiveSession) {
    await autoStartLockedMainTaskOnLoad();
  }
})();
