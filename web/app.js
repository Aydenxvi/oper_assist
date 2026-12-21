"use strict";

const $ = id => document.getElementById(id);
const languages = {en: "English", ky: "Kyrgyz", ru: "Russian", tr: "Turkish", kk: "Kazakh"};
const tabs = {open: "Open", waiting: "Waiting", assigned: "Assigned", resolved: "Resolved"};
const priorities = {urgent: "Urgent", normal: "Normal", low: "Low"};
const pageSize = 8;
const state = {board: null, tab: "open", page: 0, busy: false};
const escapeHTML = text => String(text).replace(/[&<>"']/g, c => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
})[c]);
const icon = name => `<svg aria-hidden="true"><use href="#${name}"/></svg>`;
const options = values => Object.entries(values).map(([id, name]) =>
  `<option value="${id}">${name}</option>`).join("");
const agent = id => state.board.agents.find(a => a.id === id);
const ticket = id => state.board.tickets.find(t => t.id === id);
const ready = () => state.board.plan.filter(p => p.agent !== null).length;
const inTab = (t, tab) => tab === "open" ? t.status !== "resolved" : t.status === tab;
const code = lang => `<span class="code ${lang}">${lang.toUpperCase()}</span>`;
const language = lang => `<span class="lang">${code(lang)}<span class="fullName">${languages[lang]}</span></span>`;
const statusTag = status => `<span class="status ${status}"><i></i>${tabs[status]}</span>`;

function priority(level) {
  const bars = {urgent: "M3 12V9M8 12V6M13 12V3", normal: "M3 12V9M8 12V6", low: "M3 12V9"};
  return `<span class="priority ${level}">
    <svg viewBox="0 0 16 16" aria-hidden="true"><path d="${bars[level]}" stroke-width="2.4"/></svg>
    ${priorities[level]}</span>`;
}

function elapsed(seconds) {
  const minutes = Math.max(0, Math.floor((Date.now() / 1000 - seconds) / 60));
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes}m ago`;
  if (minutes < 1440) return `${Math.floor(minutes / 60)}h ago`;
  return `${Math.floor(minutes / 1440)}d ago`;
}

function showError(text) {
  const box = $($("popup").open ? "formError" : "error");
  box.hidden = !text;
  box.textContent = text;
}

let toastTimer;
function notify(text) {
  clearTimeout(toastTimer);
  $("toast").textContent = text;
  $("toast").hidden = false;
  toastTimer = setTimeout(() => { $("toast").hidden = true; }, 3300);
}

async function request(path, data) {
  const init = data ? {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({...data, revision: state.board.revision})
  } : {};
  const response = await fetch("/api/" + path, init);
  const result = await response.json();
  if (!response.ok) {
    const error = new Error(result.error || "Request failed.");
    error.status = response.status;
    throw error;
  }
  return result;
}

async function reload(manual = false) {
  const board = await request("board");
  if (state.board && board.revision < state.board.revision) return;
  state.board = board;
  $("error").hidden = true;
  $("add").disabled = false;
  renderBoard();
  if (manual) notify("Queue refreshed");
}

async function change(path, data, success) {
  if (state.busy) return;
  state.busy = true;
  showError("");
  try {
    const result = await request(path, data);
    $("popup").close();
    notify(success(result));
    await reload();
  } catch (err) {
    if (err.status === 409) {
      // A dispatch preview must never be silently reused after a conflict.
      if (!$("content").querySelector("form")) $("popup").close();
      try { await reload(); } catch { showError("Refresh the queue before retrying."); return; }
    }
    showError(err.message);
  } finally {
    state.busy = false;
  }
}

function clearFilters(tab = "open") {
  state.tab = tab;
  state.page = 0;
  $("query").value = "";
  $("language").value = "";
}

function row(t) {
  return `<button class="ticket" data-ticket="${t.id}">
    <span class="subject"><b>${escapeHTML(t.subject)}</b>
      <span class="meta"><span>#${t.id}</span><span>${escapeHTML(t.customer)}</span>
      <span data-time="${t.created}">${elapsed(t.created)}</span></span>
    </span>
    ${language(t.language)}${priority(t.priority)}${statusTag(t.status)}
  </button>`;
}

function renderRows() {
  const q = $("query").value.trim().toLocaleLowerCase();
  const filter = $("language").value;
  const matches = state.board.tickets.filter(t =>
    inTab(t, state.tab) && (!filter || t.language === filter) &&
    [t.customer, t.subject, t.message, "#" + t.id, agent(t.agent_id)?.name || ""]
      .some(value => value.toLocaleLowerCase().includes(q))
  );
  if (state.tab === "resolved") matches.sort((a, b) => b.resolved - a.resolved);
  const last = Math.max(0, Math.ceil(matches.length / pageSize) - 1);
  state.page = Math.min(last, Math.max(0, state.page));
  const start = state.page * pageSize;
  $("rows").innerHTML = matches.length
    ? matches.slice(start, start + pageSize).map(row).join("")
    : `<div class="empty">No tickets in this view.<button id="clear">Show all open tickets</button></div>`;
  $("pagination").hidden = last === 0;
  $("pagination").innerHTML = `<span>${start + 1}–${Math.min(start + pageSize, matches.length)} of ${matches.length}</span>
    <button data-step="-1" ${!state.page ? "disabled" : ""}>Previous</button>
    <button data-step="1" ${state.page === last ? "disabled" : ""}>Next</button>`;
}

function renderInbox() {
  const counts = tab => state.board.tickets.filter(t => inTab(t, tab)).length;
  $("tabs").innerHTML = Object.entries(tabs).map(([id, name]) =>
    `<button class="tab" data-tab="${id}" aria-pressed="${id === state.tab}">${name} <strong>${counts(id)}</strong></button>`
  ).join("");
  const urgent = state.board.tickets.filter(t => t.status === "waiting" && t.priority === "urgent").length;
  $("summary").textContent = `${counts("open")} open · ${urgent} urgent waiting`;
  renderRows();
}

function agentRow(a) {
  const initials = a.name.split(" ").map(part => part[0]).join("");
  return `<div class="agent ${a.online ? "" : "off"}">
    <span class="avatar av${a.id}">${escapeHTML(initials)}</span>
    <div><b>${escapeHTML(a.name)}</b><small>${a.languages.join(" · ").toUpperCase()}</small></div>
    <span class="load" title="Active / capacity">${a.load} / ${a.capacity}</span>
    <button class="switch" role="switch" data-agent="${a.id}" aria-checked="${a.online}"
      aria-label="${escapeHTML(a.name)} available" title="${a.online ? "Pause new assignments" : "Accept assignments"}"></button>
  </div>`;
}

function renderBoard() {
  const {agents, plan, engine} = state.board;
  renderInbox();
  $("agents").innerHTML = agents.map(agentRow).join("");
  $("online").textContent = `${agents.filter(a => a.online).length} of ${agents.length} online`;
  $("matchCount").innerHTML = `${ready()} <small>of ${plan.length}</small>`;
  $("matchLabel").textContent = !plan.length ? "No tickets are waiting" :
    ready() ? "waiting tickets can be assigned" : "Check language coverage and capacity";
  $("review").disabled = !plan.length;
  $("review").innerHTML = (ready() ? "Review assignments " : "Review waiting tickets ") + icon("arrow");
  $("engine").textContent = `${engine} matcher · SQLite · Local demo`;
}

function modal(title, body) {
  $("dialogTitle").textContent = title;
  $("content").innerHTML = body;
  $("formError").hidden = true;
  $("popup").showModal();
  $("popup").scrollTop = 0;
}

function newTicket() {
  modal("New ticket", `<form id="newForm">
    <p>Use fictional details for this local demo. Choose the language the customer needs.</p>
    <label>Customer<input name="customer" required maxlength="60" autocomplete="off" placeholder="First name or alias"></label>
    <label>Subject<input name="subject" required maxlength="100" placeholder="Short summary"></label>
    <div class="two">
      <label>Language<select name="language">${options(languages)}</select></label>
      <label>Priority<select name="priority">${options(priorities)}</select></label>
    </div>
    <label>Customer message<textarea name="message" maxlength="1000" required placeholder="Enter the original message"></textarea></label>
    <div class="actions"><button class="secondary" data-cancel type="button">Cancel</button>
    <button class="primary">Create ticket</button></div>
  </form>`);
  const form = $("newForm");
  form.elements.priority.value = "normal";
  form.elements.language.value = $("language").value || "en";
  form.elements.customer.focus();
  form.onsubmit = event => {
    event.preventDefault();
    change("tickets", Object.fromEntries(new FormData(form)), result => {
      clearFilters("waiting");
      return `Ticket #${result.ticket} added to the queue`;
    });
  };
}

function details(t) {
  const name = agent(t.agent_id)?.name;
  const date = stamp => new Date(stamp * 1000).toLocaleString();
  const owner = name ? `<div class="detailStatus">${icon("check")} Assigned to ${escapeHTML(name)} · ${date(t.assigned)}</div>` : "";
  const resolution = t.resolved ? `<b>Resolution · ${date(t.resolved)}</b><p class="message">${escapeHTML(t.resolution)}</p>` : "";
  const form = t.status === "assigned" ? `<form id="resolution">
    <label>Resolution note<textarea name="resolution" required maxlength="500" placeholder="Describe the outcome"></textarea></label>
    <div class="actions"><button class="primary">${icon("check")} Resolve ticket</button></div></form>` : "";
  modal(`Ticket #${t.id}`, `<div class="detailTop">${statusTag(t.status)}${language(t.language)}${priority(t.priority)}</div>
    <h3>${escapeHTML(t.subject)}</h3>
    <p>${escapeHTML(t.customer)} · ${date(t.created)}</p>
    <p class="message" lang="${t.language}">${escapeHTML(t.message)}</p>${owner}${resolution}${form}`);
  if (form) $("resolution").onsubmit = event => {
    event.preventDefault();
    change(`tickets/${t.id}/resolve`, Object.fromEntries(new FormData(event.target)),
           () => `Ticket #${t.id} resolved · One slot released`);
  };
}

function review() {
  const list = state.board.plan.map(p => {
    const t = ticket(p.ticket);
    const outcome = p.agent ? `<b>${escapeHTML(agent(p.agent).name)}</b>`
      : `<small>${p.reason === "no_coverage" ? "No speaker online" : "At capacity"}</small>`;
    return `<div class="planRow"><div class="planName">${code(t.language)}
      <div><strong>${escapeHTML(t.subject)}</strong><small>#${t.id} · ${priorities[t.priority]}</small></div>
      </div>${icon("arrow")}${outcome}</div>`;
  }).join("");
  const action = ready() ? `<button id="confirmPlan" class="primary">Assign ${ready()} ticket${ready() === 1 ? "" : "s"} ${icon("arrow")}</button>` : "";
  modal("Routing preview", `<p>Planning across the entire waiting queue, including filtered tickets. Active assignments stay in place.</p>
    ${list}${action}`);
  if (action) $("confirmPlan").onclick = () => change("dispatch", {}, result => {
    clearFilters("assigned");
    return `${result.assigned} ticket${result.assigned === 1 ? "" : "s"} assigned`;
  });
}

$("help").onclick = () => modal("How routing works", `<div class="explain">
  <p><b>Start with urgency.</b> Urgent requests come first, then normal and low. Within each group, the oldest ticket gets priority.</p>
  <p><b>Match the whole queue.</b> Suppose Aida speaks English and Kyrgyz, while Deniz speaks English and Turkish. Sending an English ticket to Deniz leaves Aida free for the Kyrgyz ticket. The matcher can revise tentative choices to make this happen.</p>
  <p><b>Confirm once.</b> Each free slot handles one ticket. Only online agents who speak the requested language can receive new work. Resolving a ticket releases a slot.</p>
  <p><b>Try it.</b> Switch Kamila on to add Kyrgyz and Russian capacity. Compare the preview before and after.</p>
  <button class="primary" data-cancel>Got it</button></div>`);
$("dismiss").onclick = () => $("popup").close();
$("popup").onclick = e => { if (e.target.closest("[data-cancel]")) $("popup").close(); };
$("language").insertAdjacentHTML("beforeend", options(languages));
$("language").onchange = $("query").oninput = () => {
  state.page = 0;
  if (state.board) renderRows();
};
$("tabs").onclick = e => {
  const tab = e.target.closest("[data-tab]")?.dataset.tab;
  if (!tab) return;
  state.tab = tab;
  state.page = 0;
  renderInbox();
  document.querySelector('[aria-pressed="true"]').focus({preventScroll: true});
};
$("rows").onclick = e => {
  const button = e.target.closest("[data-ticket]");
  if (button) details(ticket(Number(button.dataset.ticket)));
  if (e.target.id === "clear") { clearFilters(); renderInbox(); }
};
$("pagination").onclick = e => {
  if (!e.target.dataset.step) return;
  state.page += Number(e.target.dataset.step);
  renderRows();
  $("tabs").scrollIntoView({block: "nearest"});
};
$("agents").onclick = async e => {
  const button = e.target.closest("[data-agent]");
  if (!button) return;
  const a = agent(Number(button.dataset.agent));
  await change(`agents/${a.id}`, {online: !a.online}, () =>
    a.name + (a.online ? " paused" : " is available"));
  document.querySelector(`[data-agent="${a.id}"]`)?.focus({preventScroll: true});
};
$("refresh").onclick = () => reload(true).catch(err => showError(err.message));
$("add").onclick = newTicket;
$("review").onclick = review;
document.addEventListener("keydown", event => {
  if (event.ctrlKey || event.altKey || event.metaKey || $("popup").open ||
      event.target.matches("input,textarea,select")) return;
  if (event.key === "/") { event.preventDefault(); $("query").focus(); }
  if (event.key === "n" && state.board) { event.preventDefault(); newTicket(); }
});
setInterval(() => document.querySelectorAll("[data-time]").forEach(el => {
  el.textContent = elapsed(Number(el.dataset.time));
}), 30000);
reload().catch(err => showError(err.message));
