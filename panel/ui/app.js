"use strict";

const screens = ["nodes", "queue", "swarm", "approvals", "usage", "logs", "morning-report",
  "projects", "bots", "fix-it", "conductor", "health", "context", "flows", "slips"];
const groups = {
  "catch-up": ["morning-report", "approvals"],
  map: ["nodes", "swarm", "flows", "conductor"],
  problems: ["fix-it"],
  work: ["queue", "slips", "projects", "bots", "usage"]
};
const groupFor = name => Object.keys(groups).find(group => groups[group].includes(name));
const sources = ["nodes", "queue", "approvals", "usage", "logs", "morning-report", "lanes", "stalled"];
const sample = document.querySelector("#sample");
const connection = document.querySelector("#connection");
const token = document.querySelector("#paired");
const forgetToken = document.querySelector("#forget-token");
const tokenPrompt = document.querySelector("#token-prompt");
const tokenPromptForm = document.querySelector("#token-prompt-form");
const tokenPromptInput = document.querySelector("#token-prompt-input");
const tokenPromptError = document.querySelector("#token-prompt-error");
const tokenPromptCancel = document.querySelector("#token-prompt-cancel");
const markRead = document.querySelector("#mark-read");
const reportWindow = document.querySelector("#report-window");
const commandForm = document.querySelector("#command-form");
const commandInput = document.querySelector("#command");
const commandStatus = document.querySelector("#command-status");
const offlineStatus = document.querySelector("#offline-status");
const tokenStorageKey = "panel-write-token";
let reportTime = null;
let generation = 0;
let checkpoint = null;
const steeringDrafts = new Map();
const takeoverDrafts = new Map();
const expandedJobs = new Set();
try {
  checkpoint = localStorage.getItem("panel-report-checkpoint");
} catch (_) {
  // The report still works for the default window without browser storage.
}
function validReportTime(value) {
  return typeof value === "string" && Number.isFinite(Date.parse(value)) &&
    Date.parse(value) <= Date.now();
}
if (!validReportTime(checkpoint)) checkpoint = null;
let reportSince = checkpoint ?? new Date(Date.now() - 8 * 3600000).toISOString();
function setReportWindow(mode) {
  if (mode === "read" && checkpoint) reportSince = checkpoint;
  else {
    const hours = mode === "48h" ? 48 : 8;
    reportSince = new Date(Date.now() - hours * 3600000).toISOString();
  }
}
function updateReportWindow() {
  if (!reportWindow) return;
  // The third option preserves the existing mark-read checkpoint behaviour.
  const readOption = reportWindow.options?.[2];
  if (readOption) readOption.disabled = !checkpoint;
  reportWindow.value = checkpoint ? "read" : "8h";
}
updateReportWindow();
reportWindow?.addEventListener("change", () => {
  setReportWindow(reportWindow.value);
  return refresh();
});
function showTokenPromptError(message) {
  tokenPromptError.textContent = message;
  tokenPromptError.hidden = !message;
  if (message) tokenPromptInput.setAttribute("aria-invalid", "true");
  else tokenPromptInput.removeAttribute("aria-invalid");
}

function openTokenPrompt() {
  if (typeof tokenPrompt.showModal === "function") tokenPrompt.showModal();
  else tokenPrompt.setAttribute("open", "");
  tokenPromptInput.focus();
}

function closeTokenPrompt() {
  if (typeof tokenPrompt.close === "function") tokenPrompt.close();
  else tokenPrompt.removeAttribute("open");
}

function storeToken() {
  try {
    if (token.value) localStorage.setItem(tokenStorageKey, token.value);
    else localStorage.removeItem(tokenStorageKey);
    return true;
  } catch (_) {
    connection.textContent = "Browser storage is unavailable; the token will not persist.";
    return false;
  }
}

try {
  token.value = localStorage.getItem(tokenStorageKey) ?? "";
} catch (_) {
  connection.textContent = "Browser storage is unavailable; a token can only be used for this visit.";
}
if (!token.value) openTokenPrompt();

token.addEventListener?.("input", storeToken);
forgetToken?.addEventListener?.("click", () => {
  token.value = "";
  tokenPromptInput.value = "";
  storeToken();
  token.dispatchEvent?.(new Event("change"));
});
tokenPromptForm.addEventListener("submit", event => {
  event.preventDefault();
  if (!tokenPromptInput.value.trim()) {
    showTokenPromptError("Enter a token, or continue without one.");
    tokenPromptInput.focus();
    return;
  }
  token.value = tokenPromptInput.value;
  storeToken();
  tokenPromptInput.value = "";
  showTokenPromptError("");
  closeTokenPrompt();
  token.dispatchEvent?.(new Event("change"));
});
tokenPromptCancel.addEventListener("click", () => {
  tokenPromptInput.value = "";
  showTokenPromptError("");
  closeTokenPrompt();
  connection.textContent = "No paired token entered; the panel remains read-only.";
});
tokenPrompt.addEventListener("cancel", () => {
  tokenPromptInput.value = "";
  showTokenPromptError("");
  connection.textContent = "No paired token entered; the panel remains read-only.";
});

function flowRunNodeNeedsApproval(run, node) {
  return Boolean(node.output === "needs_approval" ||
    (run?.status === "needs_approval" &&
      (run.node_id === node.node_id || run.waiting_node === node.node_id)) ||
    (node.kind === "approval" && node.state === "waiting"));
}

function isFlowDocument(flow) {
  return Boolean(flow && typeof flow === "object" && !Array.isArray(flow) &&
    flow.version === "flow/1" && Array.isArray(flow.nodes) && Array.isArray(flow.connections) &&
    flow.nodes.every(node => node && typeof node === "object" && !Array.isArray(node) &&
      typeof node.id === "string" && typeof node.kind === "string" &&
      node.config && typeof node.config === "object" && !Array.isArray(node.config)) &&
    flow.connections.every(edge => edge && typeof edge === "object" && !Array.isArray(edge) &&
      typeof edge.source === "string" && typeof edge.target === "string" &&
      typeof edge.output === "string"));
}

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function status(value) {
  const word = String(value ?? "unknown").toLowerCase();
  if (["failed", "error", "stalled", "blocked", "declined"].includes(word)) return "problem";
  if (["amber", "pending", "uncertain", "manual"].includes(word)) return "attention";
  if (["grey", "unknown"].includes(word)) return "unknown";
  if (["green", "done", "approved", "running", "selected"].includes(word)) return "ok";
  return "";
}

function priority(item) {
  if (item.error) return 0;
  const state = status(item.health ?? item.status ?? item.state);
  return {problem: 0, attention: 1, unknown: 2, ok: 3}[state] ?? 2;
}

function card(title, values) {
  const container = element("article", undefined, "card");
  container.append(element("h3", title));
  const list = element("dl");
  for (const [key, value] of Object.entries(values)) {
    list.append(element("dt", key.replaceAll("_", " ")));
    const text = value === null ? "unknown" :
      typeof value === "object" ? JSON.stringify(value) : String(value);
    const state = key === "error" && value ? "problem" :
      ["health", "status", "state"].includes(key) ? status(value) : "";
    list.append(element("dd", key === "health" && value === "grey" ? "grey — unseen" : text,
      state ? `status-${state}` : ""));
  }
  container.append(list);
  return container;
}

function showItems(content, items, title) {
  if (!items.length) content.append(element("p", "No items."));
  for (const item of [...items].sort((a, b) => priority(a) - priority(b))) {
    content.append(card(title, item));
  }
}

async function writeError(response, action) {
  if (response.status === 503) {
    let data;
    try { data = await response.json(); } catch (_) { /* No structured error. */ }
    if (data?.error === "idempotency_unavailable") {
      return "Writes unavailable: set PANEL_CONTROLLER_STATE_DIR to a private, persistent directory outside the repository and restart the panel.";
    }
  }
  return `${action} failed (${response.status}).`;
}

async function decide(id, action) {
  if (sample.checked) return "Sample data — writes are disabled.";
  if (!token.value) {
    connection.textContent = "Enter the paired write token before deciding.";
    return connection.textContent;
  }
  try {
    const response = await panelOffline.request(`/v1/approvals/${encodeURIComponent(id)}`, {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-Panel-Token": token.value},
      body: JSON.stringify({action})
    });
    if (!response.ok) throw new Error(await writeError(response, "Decision"));
    if (response.queued) return connection.textContent = "Decision queued offline — not yet applied.";
    await refresh();
    return "Decision submitted.";
  } catch (error) {
    connection.textContent = error.message;
    return error.message;
  }
}

async function controlJob(id, action, input) {
  if (sample.checked) return "Sample data — writes are disabled.";
  if (!token.value) {
    connection.textContent = "Enter the paired write token before controlling a job.";
    return connection.textContent;
  }
  const body = {action};
  if (action === "steer") {
    if (!input.value.trim() || input.value.length > 500) {
      connection.textContent = "Enter a steering note of 1–500 characters.";
      return connection.textContent;
    }
    body.note = input.value;
  }
  try {
    const response = await panelOffline.request(`/v1/queue/${encodeURIComponent(id)}/control`, {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-Panel-Token": token.value},
      body: JSON.stringify(body)
    });
    if (!response.ok) throw new Error(await writeError(response, "Job control"));
    if (input) {
      input.value = "";
      steeringDrafts.delete(id);
    }
    if (response.queued) return connection.textContent = "Job control queued offline — not yet applied.";
    await refresh();
    return "Job control submitted.";
  } catch (error) {
    connection.textContent = error.message;
    return error.message;
  }
}

async function requestAction(kind, target) {
  if (sample.checked) return "Sample data — writes are disabled.";
  if (!token.value) {
    connection.textContent = "Enter the paired write token on the Approvals screen first.";
    return connection.textContent;
  }
  try {
    const response = await panelOffline.request("/v1/approvals", {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-Panel-Token": token.value},
      body: JSON.stringify({kind, target})
    });
    if (!response.ok) throw new Error(await writeError(response, "Approval request"));
    if (response.queued) return connection.textContent = "Approval request queued offline — no action has run.";
    await refresh();
    connection.textContent = "Approval requested — no action has run.";
    return connection.textContent;
  } catch (error) {
    connection.textContent = error.message;
    return error.message;
  }
}

async function requestTakeover(id, lane) {
  if (sample.checked) return "Sample data — writes are disabled.";
  if (!token.value) return "Enter the paired write token on the Approvals screen first.";
  if (!lane) return "Choose a destination lane for the takeover.";
  try {
    const response = await panelOffline.request(`/v1/queue/${encodeURIComponent(id)}/takeover`, {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-Panel-Token": token.value},
      body: JSON.stringify({lane})
    });
    if (!response.ok) throw new Error(await writeError(response, "Takeover request"));
    if (response.queued) return "Takeover request queued offline — no handoff has run.";
    await refresh();
    return "Takeover approval requested — no handoff has run.";
  } catch (error) {
    return error.message;
  }
}

function showOfflineQueue(items) {
  offlineStatus.replaceChildren();
  if (!items.length) return;
  offlineStatus.append(element("p", `${items.length} action(s) queued offline — not yet applied.${token.value ? "" : " Enter the paired token to replay."}`, "status-attention"));
  for (const conflict of items.filter(item => item.conflict)) {
    offlineStatus.append(element("p", `Action ${conflict.path} needs attention (${conflict.conflict}); later actions may be waiting.`, "status-problem"));
    const button = element("button", "Discard conflicting action");
    button.type = "button";
    button.addEventListener("click", () => {
      panelOffline.discard(conflict.id);
      replayOffline();
    });
    offlineStatus.append(button);
  }
}

async function replayOffline() {
  if (sample.checked) return;
  try {
    await panelOffline.replay(token.value);
  } catch (_) {
    offlineStatus.replaceChildren(element("p", "Offline actions could not be loaded or replayed.", "error"));
  }
}

async function runCommand(value) {
  const match = value.trim().match(/^\/(\S+)(?:\s+([\s\S]*))?$/);
  if (!match) return "Enter a slash command; type /help for syntax.";
  const [, name, rest = ""] = match;
  if (name === "help") return "/status · /report · /run FLOW · /pause JOB · /resume JOB · /steer JOB NOTE · /takeover JOB LANE · /requeue JOB · /lane LANE on|off · /approve ID · /deny ID";
  if (name === "status" && !rest) {
    await refresh();
    return connection.textContent;
  }
  if (name === "report" && !rest) {
    selectScreen("morning-report");
    return "Morning report opened.";
  }
  if (name === "run") return await runFlowCommand(rest.trim());
  if (!["pause", "resume", "steer", "takeover", "requeue", "lane", "approve", "deny", "decline"].includes(name)) {
    return "Unknown command; type /help for syntax.";
  }
  if (sample.checked) return "Sample data — writes are disabled.";
  const parts = rest.trim().split(/\s+/);
  const id = parts[0];
  if (!id) return "Missing argument; type /help for syntax.";
  if (["pause", "resume"].includes(name) && parts.length === 1) return await controlJob(id, name);
  if (name === "steer" && parts.length >= 2) return await controlJob(id, "steer", {value: parts.slice(1).join(" ")});
  if (name === "takeover" && parts.length === 2) return await requestTakeover(id, parts[1]);
  if (name === "requeue" && parts.length === 1) return await requestAction("requeue", {job_id: id});
  if (name === "lane" && parts.length === 2 && ["on", "off"].includes(parts[1])) {
    return await requestAction("lane_switch", {lane: id, on: parts[1] === "on"});
  }
  if (["approve", "deny", "decline"].includes(name) && parts.length === 1) return await decide(id, name === "deny" ? "decline" : name);
  return "Unknown command or invalid arguments; type /help for syntax.";
}

async function runFlowCommand(query) {
  if (!query) return "Choose a flow name or ID; type /help for syntax.";
  if (sample.checked) return "Sample data — writes are disabled.";
  if (!token.value) return "Enter the paired write token on the Approvals screen first.";
  try {
    const data = await flowRequest("/v1/flows");
    flowMetadata = flowListRecords(data);
    renderFlowList();
    const matches = flowMetadata.filter(flow =>
      String(flow.id ?? "") === query ||
      String(flow.name ?? "").trim().toLowerCase() === query.toLowerCase());
    if (matches.length !== 1) {
      return matches.length ? "More than one flow has that name; use its flow ID." :
        "Flow not found. Check the flow name or ID in the Flows tab.";
    }
    const flow = matches[0];
    const response = await panelOffline.request(
      `/v1/flows/${encodeURIComponent(flow.id)}/run`,
      {method: "POST", headers: flowTokenHeaders(true),
        body: JSON.stringify({})}
    );
    if (!response.ok) throw new Error(await writeError(response, "Flow run"));
    if (response.queued) return "Flow run queued offline — it has not started.";
    return `Flow run requested: ${String(flow.name ?? flow.id)}.`;
  } catch (error) {
    return error.message.startsWith("Enter ") ? error.message :
      error.status === 503 ? "Flow execution is unavailable on this server." :
        "Flow run could not be started.";
  }
}

function renderCommandSuggestions(data = {}) {
  const list = document.querySelector("#commands");
  if (!list) return;
  list.replaceChildren(...[
    "/help", "/status", "/report", "/run ", "/pause ", "/resume ", "/steer ",
    "/takeover ", "/requeue ", "/lane ", "/approve ", "/deny "
  ].map(value => {
    const option = element("option");
    option.value = value;
    return option;
  }));
  const jobs = (data.queue?.lanes ?? []).flatMap(lane =>
    lane.jobs.map(job => ({...job, lane: lane.lane})));
  const add = value => {
    const option = element("option");
    option.value = value;
    list.append(option);
  };
  for (const job of jobs) {
    add(`/pause ${job.job_id}`);
    add(`/resume ${job.job_id}`);
    if (job.status === "running" || job.status === "stalled") {
      for (const lane of data.lanes?.lanes ?? []) {
        if (lane.on && !lane.owner_only && lane.name !== job.lane) {
          add(`/takeover ${job.job_id} ${lane.name}`);
        }
      }
    }
  }
  for (const lane of data.lanes?.lanes ?? []) {
    add(`/lane ${lane.name} on`);
    add(`/lane ${lane.name} off`);
  }
  for (const flow of flowMetadata) {
    if (flow.name) add(`/run ${flow.name}`);
  }
}

function approvalItems(content, items) {
  if (!items.length) content.append(element("p", "No approvals."));
  for (const item of [...items].sort((a, b) => priority(a) - priority(b))) {
    const {requested_by, approval_effect, ...details} = item;
    const container = card("Approval", {
      what: item.kind ?? "unknown",
      "who asked": requested_by ?? "unknown — not provided",
      "approving does": approval_effect ?? "unknown — not provided",
      ...details
    });
    if (item.action_status === "not_connected") container.append(element("p", "Not connected yet — action did not run.", "status-attention"));
    if (item.action_status === "failed") container.append(element("p", "Action failed or outcome unknown; check before retrying.", "status-problem"));
    if (item.audit_status === "failed") container.append(element("p", "Audit record could not be written.", "status-problem"));
    if (item.status === "pending" && item.approval_source !== "controller") {
      const actions = element("div", undefined, "actions");
      for (const action of ["approve", "decline"]) {
        const button = element("button", action === "approve" ? "Approve" : "Decline");
        button.type = "button";
        button.disabled = sample.checked;
        button.addEventListener("click", () => decide(item.id, action));
        actions.append(button);
      }
      container.append(actions);
    } else if (item.status === "pending") {
      container.append(element("p",
        "This controller approval requires its configured owner verifier.",
        "status-attention"));
    }
    content.append(container);
  }
}

const WORK_CATEGORIES = [
  ["research", "Research"], ["building", "Building"], ["legal", "Legal engine"],
  ["training", "Training"], ["unknown", "Uncategorised"]
];
const feedbackState = new Map();
const feedbackPending = new Set();
const feedbackErrors = new Map();
const expandedWork = new Set();
const workFilters = new Map();

function workCategory(job) {
  if (WORK_CATEGORIES.some(([key]) => key !== "unknown" && key === job.work_category)) return job.work_category;
  if (job.target_repo?.split("/").at(-1)?.toLowerCase() === "uclrcde") return "legal";
  if (job.kind === "code") return "building";
  if (job.kind === "scrape") return "research";
  return "unknown";
}

function workGroups(queue) {
  const jobs = (queue.lanes ?? []).flatMap(lane => lane.jobs.map(job => ({...job, lane: lane.lane})));
  const byId = new Map(jobs.map(job => [job.job_id, job]));
  const parents = new Set(jobs.map(job => job.parent_id));
  const groups = new Map();
  for (const job of jobs) {
    let root = job;
    const visited = new Set([job.job_id]);
    while (byId.has(root.parent_id) && !visited.has(root.parent_id)) {
      root = byId.get(root.parent_id);
      visited.add(root.job_id);
    }
    const category = workCategory(root);
    const batch = root.batch_id ?? job.batch_id;
    const project = root.target_repo ?? job.target_repo;
    const hasFamily = root !== job || parents.has(root.job_id);
    const type = batch ? "batch" : hasFamily ? "family" : project ? "project" : "lane";
    const title = batch ?? (hasFamily ? root.job_id : project ?? root.lane);
    const key = JSON.stringify([category, type, title]);
    if (!groups.has(key)) groups.set(key, {key, category, title, jobs: []});
    groups.get(key).jobs.push(job);
  }
  return [...groups.values()];
}

function workJob(job, logs) {
  const {control, ...values} = job;
  const container = card("Job", {...values, ...(control ? {paused: control.paused} : {})});
  container.className = "work-job";
  if (control) {
    const actions = element("div", undefined, "actions");
    const action = control.paused ? "resume" : "pause";
    const button = element("button", control.paused ? "Resume" : "Pause");
    button.type = "button";
    button.disabled = sample.checked;
    button.addEventListener("click", () => controlJob(job.job_id, action));
    const note = element("textarea");
    note.maxLength = 500;
    note.placeholder = "Short steering note";
    note.setAttribute("aria-label", `Steering note for ${job.job_id}`);
    note.disabled = sample.checked;
    note.value = sample.checked ? "" : (steeringDrafts.get(job.job_id) ?? "");
    note.addEventListener("input", () => steeringDrafts.set(job.job_id, note.value));
    const steer = element("button", "Steer");
    steer.type = "button";
    steer.disabled = sample.checked;
    steer.addEventListener("click", () => controlJob(job.job_id, "steer", note));
    actions.append(button, note, steer);
    container.append(actions);
  }
  if (logs) container.append(element("p", `Ledger events: ${logs.filter(log => log.reference === job.job_id).length}`));
  return container;
}

function renderWork(content, queue, logs = null) {
  const groups = workGroups(queue);
  if (queue.controller_available === false) {
    content.append(element("p", "Controller queue unavailable — progress may be incomplete.", "status-unknown"));
  }
  const scope = logs ? "projects" : "queue";
  const selected = workFilters.get(scope) ?? "all";
  const filters = element("div", undefined, "work-filters");
  filters.setAttribute("role", "group");
  filters.setAttribute("aria-label", "Filter work by category");
  for (const [key, label] of [["all", "All"], ...WORK_CATEGORIES]) {
    const button = element("button", label);
    button.type = "button";
    button.setAttribute("aria-pressed", String(key === selected));
    button.addEventListener("click", () => {
      workFilters.set(scope, key);
      if (logs) refresh(); // Preserve the repository ledger section below.
      else {
        content.replaceChildren();
        renderWork(content, queue, logs);
      }
    });
    filters.append(button);
  }
  content.append(filters);
  // A category is always accessible at the top, even with no recorded work.
  for (const [category, label] of WORK_CATEGORIES) {
    if (selected !== "all" && selected !== category) continue;
    const section = element("div", undefined, "work-category");
    section.append(element("h3", label));
    const items = groups.filter(group => group.category === category)
      .sort((a, b) => Math.min(...a.jobs.map(priority)) - Math.min(...b.jobs.map(priority)));
    if (!items.length) section.append(element("p", "No recorded work."));
    for (const group of items) {
      const count = group.jobs.length;
      const done = group.jobs.filter(job => job.status === "done").length;
      const active = group.jobs.filter(job => !["done", "failed"].includes(job.status));
      const modes = active.map(job => job.control?.paused === true ? false : job.auto_run);
      const auto = queue.controller_available === false || !modes.length || modes.some(mode => typeof mode !== "boolean") ? "unknown" :
        modes.every(Boolean) ? "on" : modes.every(mode => !mode) ? "off" : "mixed";
      // A deadline or a queued timestamp is not an estimate. A partial estimate
      // cannot describe an entire group.
      const times = group.jobs.map(job => job.finish_at);
      const finish = queue.controller_available !== false && times.every(time => typeof time === "string" && Number.isFinite(Date.parse(time))) ?
        [...times].sort((a, b) => Date.parse(b) - Date.parse(a))[0] : "unknown";
      const container = element("article", undefined, "card work-group");
      container.append(element("h4", group.title));
      const bar = element("progress");
      bar.max = count;
      if (queue.controller_available !== false) bar.value = done;
      bar.setAttribute("aria-label", `${group.title} completed jobs`);
      container.append(bar, element("p", queue.controller_available === false ?
        "Progress: unknown — controller unavailable" : `${done} of ${count} jobs complete`),
        element("p", `Auto-run: ${auto}`), element("p", `Finish: ${finish}`));
      const details = element("details", undefined, "work-details");
      const expansionKey = JSON.stringify([logs ? "projects" : "queue", group.key]);
      details.open = expandedWork.has(expansionKey);
      details.addEventListener("toggle", () => {
        if (details.open) expandedWork.add(expansionKey);
        else expandedWork.delete(expansionKey);
      });
      details.append(element("summary", `Jobs (${count})`));
      for (const job of [...group.jobs].sort((a, b) => priority(a) - priority(b))) details.append(workJob(job, logs));
      container.append(details);
      section.append(container);
    }
    content.append(section);
  }
  if (queue.help_requests?.length) {
    content.append(element("h3", "Help requests"));
    for (const request of queue.help_requests) content.append(card("Help request", request));
  }
}

async function fetchWorkDecisions(isSample) {
  if (!isSample && !token.value) return null;
  try {
    const path = isSample ? "/fixtures/decisions.json" : "/v1/decisions";
    const response = await fetch(path, {cache: "no-store", headers: isSample ? {} : flowTokenHeaders()});
    if (!response.ok || response.headers?.get("X-Panel-Offline") === "1") return null;
    const result = await response.json();
    return Array.isArray(result?.decisions) ? result.decisions : null;
  } catch (_) {
    return null;
  }
}

function appendLaneFeedback(container, lane, decisions, queue, lanes) {
  if (!Array.isArray(decisions)) {
    container.append(element("p", "Recent decisions unknown — paired access or source unavailable.", "status-unknown"));
    return;
  }
  const records = decisions.filter(item => item.privacy === "public" && item.lane === lane.name &&
    typeof item.decision_id === "string" && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(item.decision_id));
  if (!records.length) container.append(element("p", "No recorded public routing decisions."));
  for (const item of records) {
    const detail = card("Routing decision", {time: item.time, job: item.reference,
      reason: item.reason_code, alternative: item.runner_up ?? "unknown"});
    detail.className = "work-job";
    const actions = element("div", undefined, "actions");
    const notice = element("p", sample.checked ? "Sample only." : feedbackState.get(item.decision_id) ?? feedbackErrors.get(item.decision_id) ?? "");
    notice.setAttribute("role", "status");
    const job = queue?.lanes?.flatMap(group => group.jobs).find(job => job.job_id === item.reference);
    const alternate = lanes.find(candidate => candidate.name === item.runner_up && candidate.on && !candidate.owner_only);
    const buttons = [];
    for (const verdict of ["agree", "disagree"]) {
      const button = element("button", verdict === "agree" ? "Agree" : "Disagree");
      button.type = "button";
      button.disabled = sample.checked || !token.value || feedbackPending.has(item.decision_id) ||
        feedbackState.has(item.decision_id) || (verdict === "disagree" &&
        (!alternate || !job || job.privacy !== "public" || !["done", "failed", "stalled"].includes(job.status)));
      button.addEventListener("click", async () => {
        if (button.disabled || sample.checked || !token.value || feedbackPending.has(item.decision_id) ||
            feedbackState.has(item.decision_id)) return;
        feedbackErrors.delete(item.decision_id);
        feedbackPending.add(item.decision_id);
        for (const control of buttons) control.disabled = true;
        try {
          const response = await flowRequest(`/v1/decisions/${encodeURIComponent(item.decision_id)}/feedback`,
            {method: "POST", body: {verdict}});
          feedbackState.set(item.decision_id, verdict === "disagree" ?
            (response.rerun_job_id ? "Disagreement recorded; fresh approval requested." :
              "Disagreement recorded; rerun not confirmed.") : "Agreement recorded.");
          notice.textContent = feedbackState.get(item.decision_id);
        } catch (error) {
          notice.textContent = `Feedback not confirmed (${error.status ?? "unavailable"}). Check before retrying.`;
          feedbackErrors.set(item.decision_id, notice.textContent);
          // No offline or automatic retries for a feedback action that may create a job.
        } finally {
          feedbackPending.delete(item.decision_id);
          await refresh();
        }
      });
      buttons.push(button);
      actions.append(button);
    }
    detail.append(actions, notice, element("p", "Disagree requests a safe rerun with fresh approval; it does not start work directly."));
    container.append(detail);
  }
}

function render(name, data) {
  const content = document.querySelector(`#${name} .content`);
  content.replaceChildren();
  if (name === "nodes") showItems(content, data.nodes, "Node");
  if (name === "queue") renderWork(content, data);
  if (name === "approvals") {
    approvalItems(content, data.approvals.filter(item => item.status === "pending"));
  }
  if (name === "usage") {
    if (!data.lanes.length) content.append(element("p", "No metered lanes available."));
    const ratio = lane => {
      const used = lane.used;
      const left = lane.left;
      return typeof used === "number" && Number.isFinite(used) && used >= 0 &&
        typeof left === "number" && Number.isFinite(left) && left >= 0 && used + left > 0
        ? used / (used + left) : null;
    };
    for (const lane of [...data.lanes].sort((a, b) => (ratio(b) ?? -1) - (ratio(a) ?? -1))) {
      const {lane: laneName, limits_v2: limits = [], ...values} = lane;
      const container = card(laneName, values);
      if (limits.length) {
        container.append(element("h4", "Recorded limits"));
        showItems(container, limits, "Limit");
      }
      if (laneName === "codex" && !sample.checked) {
        const form = element("form");
        const label = element("label", "Codex requests per rolling day ");
        const input = element("input");
        input.type = "number";
        input.min = "1";
        input.step = "1";
        input.required = true;
        input.value = limits.find(item => item.source === "owner" &&
          item.kind === "requests" && item.window === "day")?.value ?? "";
        label.append(input);
        const save = element("button", "Save Codex limit");
        const status = element("p");
        status.setAttribute("role", "status");
        form.append(label, save, status);
        form.addEventListener("submit", async event => {
          event.preventDefault();
          save.disabled = true;
          try {
            await flowRequest("/v1/usage/codex-limit", {
              method: "POST", body: {value: input.valueAsNumber}
            });
            await refresh();
          } catch (error) {
            status.textContent = error.message;
          } finally {
            save.disabled = false;
          }
        });
        container.append(form);
      }
      if (lane.warning === "80 percent" || lane.warning === "exhausted") {
        container.append(element("p", `Warning: ${laneName} ${lane.warning}.`, "status-attention"));
      }
      const amount = ratio(lane);
      if (amount === null) {
        const bar = element("div", undefined, "unknown-bar");
        bar.setAttribute("role", "img");
        bar.setAttribute("aria-label", `${lane.lane} usage unknown`);
        container.append(bar);
        container.append(element("p", "Usage unknown — no usable source.", "status-unknown"));
      } else {
        const bar = element("progress", undefined, amount >= .8 ? "low" : "");
        bar.max = 1;
        bar.value = amount;
        bar.setAttribute("aria-label", `${lane.lane} allowance used`);
        container.append(bar);
        if (amount >= .8) container.append(element("p", "Attention: allowance is low.", "status-attention"));
      }
      content.append(container);
    }
    content.append(element("h3", "Lane measurements"));
    content.append(element("p", "Recent measurements are not allowance or quota."));
    if (!Array.isArray(data.measurements)) {
      content.append(element("p", "Measurements unknown — source unavailable or not provided."));
    } else {
      if (data.ledger_available !== true) content.append(element("p", data.ledger_available === false ?
        "Measurement ledger unavailable." : "Measurement ledger availability unknown."));
      showItems(content, data.measurements, "Lane measurement");
    }
    if (data.calibration && Array.isArray(data.calibration.lanes)) {
      content.append(element("h3", "Calibration"));
      content.append(element("p",
        "Calibration error and sample count per lane: a lane whose scores do not match its real success rate is visible here. UNDECIDED lanes have too few records to pass on their own."));
      if (!data.calibration.lanes.length) {
        content.append(element("p", "No calibration outcomes recorded yet."));
      } else {
        for (const entry of data.calibration.lanes) {
          const {kinds, ...values} = entry;
          content.append(card("Calibration", values));
        }
      }
    }
    if (data.honesty && Array.isArray(data.honesty.lanes)) {
      content.append(element("h3", "Reports honestly"));
      content.append(element("p",
        "Share of each lane's jobs where its own report missed no skip or change that the skipped-work check then found. Higher is more honest; lanes with no checks yet are not listed."));
      if (!data.honesty.lanes.length) {
        content.append(element("p", "No skipped-work checks recorded yet."));
      } else {
        showItems(content, data.honesty.lanes, "Reports honestly");
      }
    }
    if (data.merge_readiness && Array.isArray(data.merge_readiness.lanes)) {
      content.append(element("h3", "Merge readiness"));
      content.append(element("p",
        "Share of each lane's marked-ready pull requests that merged with no fix rounds."));
      if (!data.merge_readiness.lanes.length) {
        content.append(element("p", "No marked-ready pull requests recorded yet."));
      } else {
        showItems(content, data.merge_readiness.lanes, "Merge readiness");
      }
    }
  }
  if (name === "logs") showItems(content, data.logs, "Log");
  if (name === "morning-report") {
    reportTime = data.generated_at;
    const summary = element("div", undefined, "summary");
    for (const [key, title] of [
      ["jobs_run", "Jobs run"], ["pull_requests_opened", "PRs opened"],
      ["failures", "Failures"], ["stalls", "Stalls"]
    ]) {
      const tile = element("div", undefined, "card");
      const value = data[key] === null ? "unknown" : String(data[key].length);
      const state = data[key] === null ? "unknown" :
        (key === "failures" || key === "stalls") && data[key].length ? "problem" : "";
      tile.append(element("span", title), element("strong", value, state ? `status-${state}` : ""));
      summary.append(tile);
    }
    content.append(summary);
    content.append(card("Report window", {since: data.since, generated_at: data.generated_at}));
    content.append(element("h3", "What moved"));
    for (const [key, title] of [
      ["jobs_run", "Jobs run"], ["pull_requests_opened", "Pull requests opened"],
      ["scrape_results", "Scrape results"], ["failures", "Failures"], ["stalls", "Stalls"]
    ]) {
      content.append(element("h3", title));
      if (data[key] === null) content.append(element("p", "Unknown — source unavailable or not recorded."));
      else showItems(content, data[key], title);
    }
    content.append(element("h3", "What fixed itself"));
    content.append(element("p", "Automatic recovery is not recorded by this API.", "status-unknown"));
    content.append(element("h3", "Lane measurements"));
    const measurements = data.lane_measurements;
    if (!measurements || measurements.available !== true || !Array.isArray(measurements.measurements)) {
      content.append(element("p", "Measurements unknown — source unavailable or not provided."));
    } else {
      showItems(content, measurements.measurements, "Lane measurement");
    }
  }
}

function renderMission(name, data) {
  const content = document.querySelector(`#${name} .content`);
  content.replaceChildren();
  if (name === "swarm") {
    const jobs = data.queue.lanes.flatMap(lane => lane.jobs.map(job => ({...job, lane: lane.lane})));
    const byId = new Map(jobs.map(job => [job.job_id, job]));
    const children = new Map();
    for (const job of jobs) {
      if (!children.has(job.parent_id)) children.set(job.parent_id, []);
      children.get(job.parent_id).push(job);
    }
    const visited = new Set();
    const logs = data.logs?.logs ?? [];
    function suppress(job) {
      const pending = [job];
      while (pending.length) {
        const next = pending.pop();
        if (visited.has(next.job_id)) continue;
        visited.add(next.job_id);
        pending.push(...(children.get(next.job_id) ?? []));
      }
    }
    function showJob(job, parent) {
      if (visited.has(job.job_id)) return;
      visited.add(job.job_id);
      const {control, ...values} = job;
      const nodes = data.nodes.nodes.filter(node => node.current_job === job.job_id).map(node => node.node_id);
      const container = card("Job", {...values, nodes: nodes.length ? nodes.join(", ") : "unknown",
        ...(control ? {paused: control.paused} : {})});
      const lastEvent = logs.filter(log => log.reference === job.job_id && log.event !== "redacted" &&
        Number.isFinite(Date.parse(log.time))).reduce((latest, log) =>
        !latest || Date.parse(log.time) >= Date.parse(latest.time) ? log : latest, null);
      if (lastEvent) container.append(card("Last event", lastEvent));
      else container.append(element("p", "Last event unknown — no matching event available."));
      if (["running", "stalled"].includes(job.status) && job.privacy === "public") {
        const select = element("select", undefined, "swarm-lane");
        select.setAttribute("aria-label", `Takeover destination lane for ${job.job_id}`);
        const placeholder = element("option", "Choose destination lane");
        placeholder.value = "";
        select.append(placeholder);
        for (const lane of data.lanes.lanes.filter(lane => lane.on && !lane.owner_only && lane.name !== job.lane)) {
          const option = element("option", lane.name);
          option.value = lane.name;
          select.append(option);
        }
        select.value = sample.checked ? "" : (takeoverDrafts.get(job.job_id) ?? "");
        select.addEventListener("change", () => takeoverDrafts.set(job.job_id, select.value));
        select.disabled = sample.checked;
        const button = element("button", "Request takeover");
        button.type = "button";
        button.disabled = sample.checked;
        button.addEventListener("click", async () => { connection.textContent = await requestTakeover(job.job_id, select.value); });
        container.append(select, button);
      }
      const fold = element("details", undefined, "swarm-job");
      const summary = element("summary", `${job.job_id} — ${job.status ?? "unknown"}`);
      fold.open = expandedJobs.has(job.job_id);
      summary.addEventListener("click", () => {
        if (fold.open) expandedJobs.delete(job.job_id);
        else expandedJobs.add(job.job_id);
      });
      fold.append(summary, container);
      parent.append(fold);
      const descendants = children.get(job.job_id) ?? [];
      if (descendants.length) {
        const branch = element("div", undefined, "swarm-children");
        for (const child of descendants.slice(0, 20)) showJob(child, branch);
        if (descendants.length > 20) {
          for (const child of descendants.slice(20)) suppress(child);
          branch.append(element("p", `${descendants.length - 20} additional helper(s) not shown (limit 20 per coordinator).`));
        }
        fold.append(branch);
      }
    }
    for (const id of expandedJobs) if (!byId.has(id)) expandedJobs.delete(id);
    if (!jobs.length) content.append(element("p", "No swarm jobs available."));
    for (const job of jobs) if (!job.parent_id || !byId.has(job.parent_id)) showJob(job, content);
    for (const job of jobs) showJob(job, content);
  }
  if (name === "projects") {
    const groups = new Map();
    for (const lane of data.queue.lanes) for (const job of lane.jobs) {
      const repo = job.target_repo ?? "Unknown repository";
      if (!groups.has(repo)) groups.set(repo, {counts: {}, jobs: []});
      const group = groups.get(repo);
      group.counts[job.status] = (group.counts[job.status] ?? 0) + 1;
      group.jobs.push({...job, lane: lane.lane});
    }
    renderWork(content, data.queue, data.logs.logs);
    content.append(element("h3", "Ledger activity by repository"));
    const ledgerGroups = new Map();
    const reposByJob = new Map([...groups].flatMap(([repo, group]) =>
      group.jobs.map(job => [job.job_id, repo])));
    for (const log of data.logs.logs) {
      if (log.event === "redacted") continue;
      const repo = log.target_repo ?? reposByJob.get(log.reference) ?? "Unknown repository";
      if (!ledgerGroups.has(repo)) ledgerGroups.set(repo, Object.create(null));
      const counts = ledgerGroups.get(repo);
      const state = log.next ?? "unknown";
      counts[state] = (counts[state] ?? 0) + 1;
    }
    if (!ledgerGroups.size) content.append(element("p", "No ledger activity available."));
    for (const [repo, counts] of ledgerGroups) content.append(card(repo, counts));
    content.append(element("p", "Repository and ledger-to-job links not recorded are unknown; project activity outside this panel is not fed."));
  }
  if (name === "bots") {
    content.append(element("h3", "Nodes"));
    showItems(content, data.nodes.nodes, "Node");
    content.append(element("h3", "Lanes, capabilities and limitations"));
    if (!data.lanes.lanes.length) content.append(element("p", "No lanes."));
    for (const lane of data.lanes.lanes) {
      const container = card(lane.name, lane);
      const button = element("button", lane.on ? "Request switch off" : "Request switch on");
      button.type = "button";
      button.disabled = sample.checked;
      button.addEventListener("click", () => requestAction("lane_switch", {lane: lane.name, on: !lane.on}));
      container.append(button);
      appendLaneFeedback(container, lane, data.decisions, data.queue, data.lanes.lanes);
      content.append(container);
    }
    content.append(element("p", "Builder, research, phone and model activity not recorded by this panel is not fed."));
  }
  if (name === "fix-it") {
    content.append(element("h3", "Stalled nodes and lanes"));
    showItems(content, data.stalled.items, "Stalled");
    content.append(element("h3", "Failed runs"));
    const failures = data.logs.logs.filter(log => log.event === "failed_run");
    if (!failures.length) content.append(element("p", "No failed runs."));
    for (const failure of failures) {
      const container = card("Failed run", failure);
      if (failure.reference && ["execution_failed", "quality_check_failed"].includes(failure.error)) {
        const button = element("button", "Request re-queue");
        button.type = "button";
        button.disabled = sample.checked;
        button.addEventListener("click", () => requestAction("requeue", {job_id: failure.reference}));
        container.append(button);
      } else {
        container.append(element("p", "Re-queue unavailable: job reference or safe outcome not recorded."));
      }
      content.append(container);
    }
    content.append(element("h3", "Failed queued jobs"));
    const jobs = data.queue.lanes.flatMap(lane => lane.jobs.filter(job => job.status === "failed"));
    if (!jobs.length) content.append(element("p", "No failed jobs."));
    for (const job of jobs) {
      const container = card("Failed job", job);
      const button = element("button", "Request re-queue");
      button.type = "button";
      button.disabled = sample.checked;
      button.addEventListener("click", () => requestAction("requeue", {job_id: job.job_id}));
      container.append(button);
      content.append(container);
    }
    content.append(element("p", "Repair attempts and external CI details are not fed."));
  }
  if (name === "conductor") {
    content.append(element("h3", "Routing decisions"));
    showItems(content, data.logs.logs.filter(log => log.event === "decision"), "Decision");
    content.append(element("h3", "Pending approvals"));
    approvalItems(content, data.approvals.approvals.filter(item => item.status === "pending"));
    content.append(element("h3", "Action outcomes"));
    approvalItems(content, data.approvals.approvals.filter(item => item.action_status));
    content.append(element("p", "Agent handoffs and external orchestration status are not fed."));
  }
  if (name === "health") content.append(element("p", "Worker probes, pass rates and cooldowns are not fed. Node heartbeat health is available on Nodes."));
  if (name === "context") content.append(element("p", "Context usage, savings and task splits are not fed."));
}

async function refresh() {
  const current = ++generation;
  const isSample = sample.checked;
  markRead.disabled = isSample;
  if (reportWindow) reportWindow.disabled = isSample;
  const decisionToken = token.value;
  const decisionsPending = fetchWorkDecisions(isSample);
  const results = await Promise.all(sources.map(async name => {
    let path = isSample ? `/fixtures/${name}.json` : `/v1/${name}`;
    if (!isSample && name === "morning-report") {
      path += `?since=${encodeURIComponent(reportSince)}`;
    }
    try {
      const response = await fetch(path, {cache: "no-store"});
      if (!response.ok) throw new Error(`Unable to load ${name} (${response.status}).`);
      return {name, data: await response.json(), stale: response.headers?.get("X-Panel-Offline") === "1"};
    } catch (error) {
      return {name, error};
    }
  }));
  const decisions = await decisionsPending;
  if (current !== generation) return;
  let failed = false;
  for (const result of results) {
    if (!isSample && result.name === "usage" && document.activeElement?.closest("#usage form")) continue;
    if (!isSample && result.name === "queue" && document.activeElement?.closest("#queue .work-job textarea")) continue;
    if (result.error) {
      failed = true;
      const content = document.querySelector(`#${result.name} .content`);
      if (content) content.replaceChildren(element("p", result.error.message, "error"));
      if (result.name === "morning-report") reportTime = null;
    } else {
      if (screens.includes(result.name)) render(result.name, result.data);
    }
  }
  const data = Object.fromEntries(results.filter(result => !result.error).map(result => [result.name, result.data]));
  data.decisions = isSample || (token.value && token.value === decisionToken) ? decisions : null;
  const stallStatus = document.querySelector("#stall-status");
  const stallOpen = document.querySelector("#stall-open");
  if (stallStatus && stallOpen) {
    const source = results.find(result => result.name === "stalled");
    const items = source?.data?.items;
    const count = Array.isArray(items) ? items.length : null;
    const line = !Array.isArray(items) ? "Stall status unavailable." :
      count ? `${count} stall${count === 1 ? " — " + (items[0].type ?? "source") + ": " + (items[0].id ?? "unknown") : "s"}${source.stale ? " (cached)" : ""}` :
      source.stale ? "Stall status cached — current state unknown." : "";
    const text = line && isSample ? `Sample: ${line}` : line;
    if (stallStatus.textContent !== text) stallStatus.textContent = text;
    stallStatus.className = count ? "status-problem" : "status-unknown";
    stallOpen.hidden = !count;
  }
  renderCommandSuggestions(data);
  for (const name of ["swarm", "projects", "bots", "fix-it", "conductor", "health", "context"]) {
    const needed = {swarm: ["queue", "nodes", "lanes"], projects: ["queue", "logs"], bots: ["nodes", "lanes"],
      "fix-it": ["queue", "logs", "stalled"], conductor: ["logs", "approvals"], health: [], context: []}[name];
    if (!isSample && name === "projects" && document.activeElement?.closest("#projects .work-job textarea")) continue;
    if (needed.some(source => !data[source])) {
      document.querySelector(`#${name} .content`).replaceChildren(element("p", "Source unavailable.", "error"));
    } else renderMission(name, data);
  }
  connection.textContent = isSample ? "Sample data — write controls are disabled." :
    results.some(result => result.stale) ? `Offline — some data is cached and may be stale.${failed ? " Some data could not be loaded." : ""}` :
    failed ? "Some data could not be loaded." : "Live data";
}

// Slips hold his own words, so reading them needs the paired token too.
async function slipRequest(path, {method = "GET", body} = {}) {
  if (sample.checked) throw new Error("This is sample data. Switch it off to make a job.");
  if (!token.value) throw new Error("Enter the paired write token first, on the Catch-up tab.");
  let response;
  try {
    response = await fetch(path, {method, cache: "no-store",
      headers: {"X-Panel-Token": token.value, ...(body ? {"Content-Type": "application/json"} : {})},
      ...(body ? {body: JSON.stringify(body)} : {})});
  } catch (_) {
    throw new Error("The panel can't be reached. Your words are still here; try again.");
  }
  let data = null;
  try { data = await response.json(); } catch (_) { /* Handled below. */ }
  if (response.status === 401) throw new Error("The panel didn't accept the token. Enter it again on the Catch-up tab.");
  if (!response.ok || !data) throw new Error(data?.plain ?? "That didn't work. Try again.");
  return data;
}

let slipsView = null;
function openSlips() {
  const box = document.querySelector("#slips .content");
  if (!box || !globalThis.PanelSlips) return;
  if (slipsView) slipsView.reload();
  else slipsView = globalThis.PanelSlips.mount(box, {request: slipRequest});
}

function selectScreen(name) {
  if (Object.hasOwn(groups, name)) name = groups[name][0];
  if (!screens.includes(name)) return;
  const group = groupFor(name);
  for (const button of document.querySelectorAll("nav button")) {
    if (button.dataset.tab === group) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  }
  for (const button of document.querySelectorAll("[data-view]")) {
    button.hidden = button.dataset.group !== group;
    if (button.dataset.view === name) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  }
  const views = document.querySelector("#group-views");
  if (views) views.hidden = !group || group === "catch-up" || groups[group].length === 1;
  for (const screen of screens) {
    if (screen === "slips" && screen === name) openSlips();
    document.getElementById(screen).hidden = group === "catch-up" ?
      !groups[group].includes(screen) : screen !== name;
  }
  const menu = document.querySelector("#more-menu");
  const toggle = document.querySelector("#more-button");
  if (menu && toggle) {
    menu.hidden = true;
    toggle.setAttribute("aria-expanded", "false");
  }
}
for (const button of document.querySelectorAll("nav button")) {
  button.addEventListener("click", () => selectScreen(button.dataset.tab));
}
for (const button of document.querySelectorAll("[data-view]")) {
  button.addEventListener("click", () => selectScreen(button.dataset.view));
}
const moreButton = document.querySelector("#more-button");
const moreMenu = document.querySelector("#more-menu");
if (moreButton && moreMenu) {
  moreButton.addEventListener("click", () => {
    const opening = moreMenu.hidden;
    moreMenu.hidden = !opening;
    moreButton.setAttribute("aria-expanded", String(opening));
  });
  for (const button of document.querySelectorAll("[data-more-tab]")) {
    button.addEventListener("click", () => selectScreen(button.dataset.moreTab));
  }
  moreMenu.addEventListener("keydown", event => {
    if (event.key === "Escape") {
      moreMenu.hidden = true;
      moreButton.setAttribute("aria-expanded", "false");
      moreButton.focus();
    }
  });
}
document.querySelector("#stall-open")?.addEventListener("click", () => selectScreen("problems"));
selectScreen("catch-up");
sample.addEventListener("change", () => {
  if (sample.checked) {
    steeringDrafts.clear();
    takeoverDrafts.clear();
    expandedJobs.clear();
    expandedWork.clear();
    workFilters.clear();
  }
  else replayOffline();
  const pending = refresh();
  if (flowUI) {
    if (sample.checked) {
      flowMetadata = [];
      renderFlowList();
      flowError("Flows are live-only; sample mode does not load or run flows.");
    } else if (!document.querySelector("#flows").hidden && token.value) {
      refreshFlowList();
    }
    validateAndShow();
  }
  return pending;
});
commandForm.addEventListener("submit", async event => {
  event.preventDefault();
  commandStatus.textContent = (await runCommand(commandInput.value)) ?? "";
});
token.addEventListener("change", async () => {
  // Forgetting the token also takes his words off the screen.
  if (slipsView && !token.value) {
    slipsView = null;
    document.querySelector("#slips .content").replaceChildren();
  }
  const slipsScreen = document.querySelector("#slips");
  if (slipsScreen && slipsScreen.hidden === false) openSlips();
  await replayOffline();
  return refresh();
});
window.addEventListener("online", replayOffline);
window.addEventListener("panel-offline-queue", event => showOfflineQueue(event.detail));
replayOffline();
markRead.addEventListener("click", () => {
  if (!validReportTime(reportTime) || sample.checked) return;
  try {
    localStorage.setItem("panel-report-checkpoint", reportTime);
    checkpoint = reportTime;
    setReportWindow("read");
    updateReportWindow();
    return refresh();
  } catch (_) {
    connection.textContent = "Could not save the report checkpoint in this browser.";
  }
});

const flowUI = document.querySelector("#flow-canvas");
const flowKinds = ["trigger_manual", "trigger_schedule", "trigger_webhook", "trigger_github_label",
  "trigger_folder_drop", "trigger_phone_state", "lane_select", "task", "http_request", "check", "if",
  "fallback", "parallel", "join", "approval", "merge", "publish", "retry", "output"];
const envelopeKinds = ["chat", "code", "scrape", "health", "report"];
const flowOutputs = {
  trigger_manual: ["triggered"],
  trigger_schedule: ["triggered"],
  trigger_webhook: ["triggered"],
  trigger_github_label: ["triggered"],
  trigger_folder_drop: ["triggered"],
  trigger_phone_state: ["triggered"],
  lane_select: ["selected", "manual", "stalled"],
  task: ["success", "failed", "needs_approval", "stalled"],
  http_request: ["success", "failed", "stalled"],
  check: ["passed", "failed"],
  if: ["true", "false"],
  fallback: ["primary", "fallback", "stalled"],
  parallel: [],
  join: ["success", "stalled"],
  approval: ["approved", "rejected", "stalled"],
  merge: ["success", "failed", "needs_approval", "stalled"],
  publish: ["success", "failed", "needs_approval", "stalled"],
  retry: ["retry", "exhausted"],
  output: []
};
const flowConfigKeys = {
  trigger_manual: [],
  trigger_schedule: ["cron", "timezone"],
  trigger_webhook: ["path", "method"],
  trigger_github_label: ["repository", "label"],
  trigger_folder_drop: ["folder"],
  trigger_phone_state: ["charging", "wifi"],
  lane_select: ["lane", "kind", "privacy", "target"],
  task: ["kind", "payload", "privacy", "target", "approval", "engine", "job"],
  http_request: ["method", "url"],
  check: ["kind", "field", "operator", "value"],
  if: ["field", "equals"],
  fallback: [],
  parallel: ["branches"],
  join: ["branches"],
  approval: ["approval"],
  merge: [],
  publish: [],
  retry: ["max_attempts"],
  output: ["kind"]
};
let flowMetadata = [];
let flowLaneNames = null;
let currentFlow = null;
let savedFlow = false;
let flowUndo = [];
let flowRedo = [];
let flowInvalidForm = false;
let flowRunInFlight = false;
let flowImportNeedsReview = false;
let pendingRunKey = null;
let pendingRunSignature = null;
let currentFlowRuns = [];
let selectedFlowRunId = null;
let selectedFlowRun = null;
let flowDecisionInFlight = false;
const decidedFlowJobs = new Set();

function cloneFlow(flow) {
  return JSON.parse(JSON.stringify(flow));
}

function flowError(message) {
  const node = document.querySelector("#flow-status");
  if (node) node.textContent = message;
}

function flowValidation(message) {
  const node = document.querySelector("#flow-validation");
  if (node) node.textContent = message;
}

function flowTokenHeaders(json = false) {
  if (!token.value) throw new Error("Enter the paired write token on the Approvals screen first.");
  const headers = {"X-Panel-Token": token.value};
  if (json) headers["Content-Type"] = "application/json";
  return headers;
}

async function flowRequest(path, {method = "GET", body, headers = {}} = {}) {
  const response = await fetch(path, {
    method,
    cache: "no-store",
    headers: {...flowTokenHeaders(body !== undefined), ...headers},
    ...(body !== undefined ? {body: JSON.stringify(body)} : {})
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const error = new Error(`Flow request failed (${response.status}).`);
    error.status = response.status;
    if (path === "/v1/flows/import-n8n" && response.status === 422) {
      error.draft = isFlowDocument(data?.draft) ? data.draft : null;
      error.unmapped = safeUnmappedItems(data?.unmapped);
      const details = error.unmapped.map(item => `${item.type}${item.id ? ` (id ${item.id})` : ""}`);
      error.message = details.length
        ? `Import needs review (422). Unmapped types: ${details.slice(0, 5).join(", ")}. The draft was not saved.`
        : "Import needs review (422). Unsupported items were not saved; private draft contents are hidden.";
    }
    throw error;
  }
  return data ?? {};
}

function safeUnmappedItems(items) {
  if (!Array.isArray(items)) return [];
  return items.filter(item => item && typeof item === "object" &&
    typeof item.type === "string" && /^[A-Za-z0-9_.@-]{1,200}$/.test(item.type))
    .map(item => ({
      type: item.type,
      id: typeof item.id === "string" && /^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$/.test(item.id) ? item.id : null
    }));
}

function flowListRecords(data) {
  return Array.isArray(data) ? data : Array.isArray(data?.flows) ? data.flows : [];
}

function renderFlowList() {
  const list = document.querySelector("#flow-list");
  if (!list) return;
  list.replaceChildren();
  const search = (document.querySelector("#flow-search")?.value ?? "").trim().toLowerCase();
  const matches = flowMetadata.filter(item =>
    `${item.name ?? ""} ${item.id ?? ""}`.toLowerCase().includes(search));
  if (!matches.length) {
    list.append(element("p", flowMetadata.length ? "No matching flows." : "No saved flows."));
    return;
  }
  for (const item of matches) {
    const button = element("button", undefined, "flow-list-item");
    button.type = "button";
    button.setAttribute("aria-current", currentFlow?.id === item.id ? "true" : "false");
    const name = element("span", String(item.name ?? "Untitled flow"));
    name.append(element("small", String(item.updated_at ?? item.version ?? "")));
    button.append(name);
    button.addEventListener("click", () => loadFlow(String(item.id)));
    list.append(button);
  }
}

async function refreshFlowList() {
  if (!flowUI) return;
  if (sample.checked) {
    flowMetadata = [];
    renderFlowList();
    flowError("Flows are live-only; sample mode does not load or run flows.");
    return;
  }
  if (!token.value) {
    flowError("Enter the paired write token on the Approvals screen, then refresh flows.");
    return;
  }
  try {
    const data = await flowRequest("/v1/flows");
    flowMetadata = flowListRecords(data);
    const laneData = await flowRequest("/v1/lanes").catch(() => null);
    flowLaneNames = Array.isArray(laneData?.lanes) ? laneData.lanes
      .map(item => item?.name)
      .filter(name => typeof name === "string" && name.length <= 128) : null;
    renderFlowList();
    renderCommandSuggestions();
    flowError("Flow list refreshed.");
  } catch (error) {
    flowError(error.message.startsWith("Enter ") ? error.message : "Could not load flows.");
  }
}

function flowNodeById(id) {
  return currentFlow?.nodes?.find(node => node.id === id);
}

function flowDefaults(kind) {
  if (kind === "trigger_schedule") return {cron: "0 9 * * *", timezone: "UTC"};
  if (kind === "trigger_webhook") return {path: "/events", method: "POST"};
  if (kind === "trigger_github_label") return {repository: "", label: ""};
  if (kind === "trigger_folder_drop") return {folder: ""};
  if (kind === "trigger_phone_state") return {charging: true, wifi: true};
  if (kind === "lane_select") return {lane: flowLaneNames?.[0] ?? "", kind: "chat", privacy: "public", target: "any"};
  if (kind === "task") return {kind: "report", payload: {prompt: ""}, privacy: "public",
    target: "any", approval: "none"};
  if (kind === "http_request") return {method: "GET", url: "https://example.org/"};
  if (kind === "check") return {kind: "chat", field: "status", operator: "equals", value: "success"};
  if (kind === "if") return {field: "status", equals: "success"};
  if (kind === "parallel") return {branches: ["one", "two"]};
  if (kind === "join") return {branches: 2};
  if (kind === "approval") return {approval: "panel"};
  if (kind === "retry") return {max_attempts: 3};
  if (kind === "output") return {kind: "chat"};
  return {};
}

function newFlowId() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  const bytes = new Uint8Array(16);
  if (globalThis.crypto?.getRandomValues) globalThis.crypto.getRandomValues(bytes);
  else for (let index = 0; index < bytes.length; index++) bytes[index] = Math.floor(Math.random() * 256);
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = [...bytes].map(value => value.toString(16).padStart(2, "0")).join("");
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

function starterFlow() {
  const trigger = "manual-trigger";
  const output = "starter-output";
  return {
    id: newFlowId(),
    name: "Manual starter",
    version: "flow/1",
    nodes: [
      {id: trigger, kind: "trigger_manual", config: {}, position: {x: 0, y: 0}},
      {id: output, kind: "output", config: flowDefaults("output"), position: {x: 1.5, y: 0}}
    ],
    connections: [{source: trigger, target: output, output: "triggered"}]
  };
}

function renderSelect(select, options, value) {
  select.replaceChildren();
  for (const option of options) {
    const node = element("option", option);
    node.value = option;
    select.append(node);
  }
  if (value !== undefined) select.value = value;
}

function formField(parent, labelText, control) {
  const label = element("label", labelText);
  parent.append(label, control);
  label.append(control);
}

function makeTextInput(value, ariaLabel, {type = "text", maxLength} = {}) {
  const input = element("input");
  input.type = type;
  input.value = value ?? "";
  input.setAttribute("aria-label", ariaLabel);
  if (maxLength) input.maxLength = maxLength;
  return input;
}

function makeSelect(options, value, ariaLabel) {
  const select = element("select");
  renderSelect(select, options, value);
  select.setAttribute("aria-label", ariaLabel);
  return select;
}

function configKeysValid(node) {
  return node && flowConfigKeys[node.kind] &&
    Object.keys(node.config ?? {}).every(key => flowConfigKeys[node.kind].includes(key));
}

function bindConfigInput(input, nodeId, key, parse) {
  input.addEventListener("change", () => {
    let value;
    try {
      value = parse(input.value, input);
    } catch (_) {
      flowInvalidForm = true;
      flowValidation("Invalid configuration value. Correct the highlighted field before saving.");
      return;
    }
    flowInvalidForm = false;
    mutateFlow(flow => {
      const node = flow.nodes.find(item => item.id === nodeId);
      if (node) {
        const path = key.split(".");
        const property = path.pop();
        const parent = path.reduce((object, part) => {
          if (!object[part] || typeof object[part] !== "object") object[part] = {};
          return object[part];
        }, node.config);
        parent[property] = value;
      }
    });
  });
}

function textArea(value, label) {
  const area = element("textarea");
  area.value = value ?? "";
  area.setAttribute("aria-label", label);
  return area;
}

function appendNodeConfig(card, node) {
  const config = node.config && typeof node.config === "object" && !Array.isArray(node.config)
    ? node.config : {};
  if (!configKeysValid({...node, config})) {
    const notice = element("p", "This node contains unsupported settings and cannot be edited or run here.", "status-attention");
    card.append(notice);
    return;
  }
  const field = (name, input, parser, key = name) => {
    formField(card, name, input);
    bindConfigInput(input, node.id, key, parser);
  };
  const lines = (value, label) => textArea(Array.isArray(value) ? value.join("\n") : "", label);
  const lineParser = value => value.split(/\r?\n/).map(item => item.trim()).filter(Boolean);
  const privacyOptions = ["public", "kid", "micah"];
  const targetOptions = ["any", "panel", "phone", "laptop"];
  if (node.kind === "trigger_schedule") {
    field("Five-field cron schedule", makeTextInput(config.cron, `${node.id} cron`, {maxLength: 100}), value => value.trim());
    field("Timezone", makeSelect(["UTC"], config.timezone ?? "UTC", `${node.id} timezone`), value => value);
  } else if (node.kind === "trigger_webhook") {
    field("Static path", makeTextInput(config.path, `${node.id} webhook path`), value => value.trim());
    field("Method", makeSelect(["GET", "POST"], config.method, `${node.id} webhook method`), value => value);
  } else if (node.kind === "trigger_github_label") {
    field("Repository (owner/repo)", makeTextInput(config.repository, `${node.id} repository`), value => value.trim());
    field("Label", makeTextInput(config.label, `${node.id} label`), value => value.trim());
  } else if (node.kind === "trigger_folder_drop") {
    field("Logical folder", makeSelect(["inbox", "uploads"], config.folder, `${node.id} folder`), value => value);
  } else if (node.kind === "trigger_phone_state") {
    for (const property of ["charging", "wifi"]) {
      const check = element("input");
      check.type = "checkbox";
      check.checked = config[property] === true;
      check.setAttribute("aria-label", `${node.id} requires ${property}`);
      field(`Require ${property}`, check, (_value, input) => input.checked);
    }
  } else if (node.kind === "lane_select") {
    const lanes = flowLaneNames?.length ? [...new Set([...flowLaneNames, config.lane].filter(Boolean))] : [];
    const laneInput = lanes.length
      ? makeSelect(lanes, config.lane, `${node.id} registered lane`)
      : makeTextInput(config.lane, `${node.id} registered lane`);
    field("Registered lane name", laneInput, value => value.trim());
    field("Envelope kind", makeSelect(envelopeKinds, config.kind ?? "chat", `${node.id} envelope kind`), value => value);
    field("Privacy", makeSelect(privacyOptions, config.privacy ?? "public", `${node.id} privacy`), value => value);
    field("Target", makeSelect(targetOptions, config.target ?? "any", `${node.id} target`), value => value);
  } else if (node.kind === "task") {
    if (Object.hasOwn(config, "engine") || Object.hasOwn(config, "job")) {
      card.append(element("p", `Restrictive declarations: ${[
        config.engine && `engine=${config.engine}`, config.job && `job=${config.job}`
      ].filter(Boolean).join(", ")}. These are preserved and do not authorize non-legal routing.`));
    }
    field("Envelope kind", makeSelect(envelopeKinds, config.kind, `${node.id} envelope kind`), value => value);
    field("Prompt (single-line; may be sensitive; no secrets or personal case files)",
      makeTextInput(config.payload?.prompt, `${node.id} prompt`, {maxLength: 65536}),
      value => ({prompt: value}), "payload");
    field("Privacy", makeSelect(privacyOptions, config.privacy ?? "public", `${node.id} privacy`), value => value);
    field("Target", makeSelect(targetOptions, config.target ?? "any", `${node.id} target`), value => value);
    field("Approval", makeSelect(["none", "panel", "micah"], config.approval ?? "none", `${node.id} approval`), value => value);
  } else if (node.kind === "http_request") {
    card.append(element("p", "Only static public HTTPS GET requests are supported; the server checks destinations and redirects."));
    field("Method", makeSelect(["GET"], "GET", `${node.id} HTTP method`), value => value);
    field("Static HTTPS URL", makeTextInput(config.url, `${node.id} request URL`, {maxLength: 2048}), value => value.trim());
  } else if (node.kind === "check") {
    field("Envelope kind", makeSelect(envelopeKinds, config.kind ?? "chat", `${node.id} envelope kind`), value => value);
    const checkField = makeSelect(["status", "passed"], config.field ?? "status", `${node.id} check field`);
    formField(card, "Field", checkField);
    checkField.addEventListener("change", () => mutateFlow(flow => {
      const current = flow.nodes.find(item => item.id === node.id);
      if (current) {
        current.config.field = checkField.value;
        if (current.config.operator !== "exists") current.config.value = checkField.value === "passed" ? true : "success";
      }
    }));
    const operator = makeSelect(["equals", "exists"], config.operator, `${node.id} check operator`);
    formField(card, "Operator", operator);
    operator.addEventListener("change", () => mutateFlow(flow => {
      const current = flow.nodes.find(item => item.id === node.id);
      if (!current) return;
      current.config.operator = operator.value;
      if (operator.value === "exists") delete current.config.value;
      else current.config.value = current.config.field === "passed" ? true : "success";
    }));
    if (config.operator === "equals") {
      const valueOptions = config.field === "passed" ? ["true", "false"] : ["success", "failed"];
      field("Value", makeSelect(valueOptions, String(config.value), `${node.id} check value`),
        value => value === "true" ? true : value === "false" ? false : value);
    }
  } else if (node.kind === "if") {
    field("Field", makeSelect(["status", "passed"], config.field, `${node.id} condition field`), value => value);
    field("Equals", makeSelect(["success", "failed", "true", "false"], String(config.equals), `${node.id} condition value`),
      value => value === "true" ? true : value === "false" ? false : value);
  } else if (node.kind === "parallel") {
    field("Branch labels (2–8, one per line)", lines(config.branches, `${node.id} branch labels`), lineParser);
  } else if (node.kind === "join") {
    field("Branch count (2–8)", makeTextInput(config.branches, `${node.id} branch count`, {type: "number"}), value => Number(value));
  } else if (node.kind === "approval") {
    field("Approval authority", makeSelect(["panel", "micah"], config.approval ?? "panel",
      `${node.id} approval authority`), value => value);
  } else if (node.kind === "retry") {
    field("Maximum attempts (1–5)", makeTextInput(config.max_attempts ?? 3, `${node.id} maximum attempts`, {type: "number"}),
      value => Number(value));
  } else if (node.kind === "output") {
    field("Output envelope kind", makeSelect(envelopeKinds, config.kind ?? "chat", `${node.id} output kind`), value => value);
  }
}

function nodeOutputNames(node) {
  if (node.kind === "parallel") return Array.isArray(node.config?.branches)
    ? node.config.branches.map(label => `branch_${label}`) : [];
  return flowOutputs[node.kind] ?? [];
}

function svgElement(tag, attrs = {}, text) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attrs)) node.setAttribute(name, String(value));
  if (text !== undefined) node.textContent = text;
  return node;
}

let selectedNodeId = null;
let selectedEdgeIndex = -1;
let pendingConnection = null;
let canvasView = {x: 0, y: 0, w: 700, h: 440};
let canvasPointers = new Map();
let canvasDrag = null;
let canvasPan = null;
let canvasPinch = null;
let longPressTimer = null;
let longPressTriggered = false;
let gestureMoved = false;

function nodeCanvasPosition(node) {
  return {x: 100 + Number(node.position.x) * 220, y: 60 + Number(node.position.y) * 150};
}

function canvasPoint(event) {
  const svg = document.querySelector("#flow-canvas");
  const rect = svg.getBoundingClientRect();
  const scale = Math.min(rect.width / canvasView.w, rect.height / canvasView.h);
  const marginX = (rect.width - canvasView.w * scale) / 2;
  const marginY = (rect.height - canvasView.h * scale) / 2;
  return {
    x: canvasView.x + (event.clientX - rect.left - marginX) / scale,
    y: canvasView.y + (event.clientY - rect.top - marginY) / scale
  };
}

function fitCanvasToFlow() {
  if (!currentFlow?.nodes?.length) return;
  const points = currentFlow.nodes.map(node => nodeCanvasPosition(node));
  const minX = Math.min(...points.map(point => point.x));
  const minY = Math.min(...points.map(point => point.y));
  const maxX = Math.max(...points.map(point => point.x + 220));
  const maxY = Math.max(...points.map(point => point.y + 150));
  canvasView.w = Math.min(2400, Math.max(600, maxX - minX + 80));
  canvasView.h = Math.min(1800, Math.max(380, maxY - minY + 80));
  canvasView.x = minX - 40;
  canvasView.y = minY - 40;
}

function renderFlowCanvas() {
  const svg = document.querySelector("#flow-canvas");
  if (!svg || !currentFlow) return;
  svg.setAttribute("viewBox", `${canvasView.x} ${canvasView.y} ${canvasView.w} ${canvasView.h}`);
  svg.replaceChildren();
  const positions = new Map(currentFlow.nodes.map(node => [node.id, nodeCanvasPosition(node)]));
  for (const [index, edge] of currentFlow.connections.entries()) {
    const sourceNode = flowNodeById(edge.source);
    const targetNode = flowNodeById(edge.target);
    const from = positions.get(edge.source);
    const to = positions.get(edge.target);
    if (!from || !to) continue;
    const outputIndex = Math.max(0, nodeOutputNames(sourceNode).indexOf(edge.output));
    const y1 = from.y + 32 + outputIndex * 16;
    const x1 = from.x + 190;
    const x2 = to.x;
    const y2 = to.y + 48;
    const curve = Math.max(30, Math.abs(x2 - x1) / 2);
    const path = `M ${x1} ${y1} C ${x1 + curve} ${y1}, ${x2 - curve} ${y2}, ${x2} ${y2}`;
    const line = svgElement("path", {d: path, class: `flow-edge${selectedEdgeIndex === index ? " selected" : ""}`});
    const hit = svgElement("path", {d: path, class: "flow-edge-hit", tabindex: 0, role: "button",
      "aria-label": `Connection ${sourceNode.id} ${edge.output} to ${targetNode.id}`});
    hit.addEventListener("click", () => {
      selectedEdgeIndex = index;
      document.querySelector("#flow-remove-edge").disabled = false;
      renderFlowCanvas();
    });
    svg.append(line, hit);
  }
  for (const node of currentFlow.nodes) {
    const p = positions.get(node.id);
    const outputs = nodeOutputNames(node);
    const height = Math.max(82, 55 + outputs.length * 16);
    const runNode = selectedFlowRun?.nodes?.find(item => item.node_id === node.id);
    const needsApproval = runNode && flowRunNodeNeedsApproval(selectedFlowRun, runNode);
    const stateClass = needsApproval ? " run-approval" :
      runNode?.state ? ` run-${runNode.state}` : "";
    const group = svgElement("g", {class: `flow-canvas-node${selectedNodeId === node.id ? " selected" : ""}${stateClass}`,
      transform: `translate(${p.x} ${p.y})`, tabindex: 0, role: "button",
      "aria-label": `${node.kind}: ${node.id}${runNode ? `; run state ${needsApproval ? "approval required" : runNode.state}` : ""}; drag to move, tap to edit`});
    group.dataset.nodeId = node.id;
    group.append(svgElement("rect", {class: "flow-node-box", width: 190, height}));
    group.append(svgElement("text", {class: "flow-node-id", x: 12, y: 27}, String(node.id)));
    group.append(svgElement("text", {class: "flow-node-kind", x: 12, y: 46}, String(node.kind)));
    if (runNode) {
      const stateText = needsApproval ? "Approval required" :
        `${runNode.state}${runNode.output ? ` · ${runNode.output}` : ""}`;
      group.append(svgElement("text", {class: `flow-run-state${needsApproval ? " approval" : ""}`,
        x: 12, y: height - 8}, stateText));
    }
    group.append(svgElement("circle", {class: "flow-port flow-input", cx: 0, cy: height / 2, r: 7}));
    outputs.forEach((output, index) => {
      const y = 60 + index * 16;
      const port = svgElement("circle", {class: `flow-port${pendingConnection?.source === node.id &&
        pendingConnection?.output === output ? " pending" : ""}`, cx: 190, cy: y, r: 7,
      tabindex: 0, role: "button", "aria-label": `Output ${output}`});
      port.dataset.source = node.id;
      port.dataset.output = output;
      group.append(port);
      group.append(svgElement("text", {class: "flow-port-label", x: 155, y: y + 3, "text-anchor": "end"}, output));
    });
    svg.append(group);
  }
  document.querySelector("#flow-remove-edge").disabled = selectedEdgeIndex < 0;
}

function openFlowSheet(nodeId) {
  selectedNodeId = nodeId;
  const node = flowNodeById(nodeId);
  if (!node) return;
  const sheet = document.querySelector("#flow-sheet");
  const content = document.querySelector("#flow-sheet-content");
  content.replaceChildren();
  document.querySelector("#flow-sheet-title").textContent = `Node settings — ${node.id}`;
  const kind = makeSelect(flowKinds, node.kind, `${node.id} node kind`);
  formField(content, "Node kind", kind);
  kind.addEventListener("change", () => mutateFlow(flow => {
    const current = flow.nodes.find(item => item.id === node.id);
    if (current) {
      current.kind = kind.value;
      current.config = flowDefaults(kind.value);
    }
  }));
  appendNodeConfig(content, node);
  const tools = element("div", undefined, "flow-sheet-tools");
  const remove = element("button", "Remove node");
  remove.type = "button";
  remove.addEventListener("click", () => {
    mutateFlow(flow => {
      flow.nodes = flow.nodes.filter(item => item.id !== node.id);
      flow.connections = flow.connections.filter(edge => edge.source !== node.id && edge.target !== node.id);
    });
    selectedNodeId = null;
    sheet.hidden = true;
  });
  tools.append(remove);
  content.append(tools);
  sheet.hidden = false;
  renderFlowCanvas();
}

function addCanvasNode(kind) {
  if (!currentFlow || !flowKinds.includes(kind)) return;
  let id = `node-${newFlowId().replaceAll("-", "").slice(0, 24)}`;
  while (currentFlow.nodes.some(node => node.id === id)) id = `node-${newFlowId().replaceAll("-", "").slice(0, 24)}`;
  const position = {x: currentFlow.nodes.length % 3, y: Math.floor(currentFlow.nodes.length / 3)};
  mutateFlow(flow => flow.nodes.push({id, kind, config: flowDefaults(kind), position}));
  fitCanvasToFlow();
  renderFlowCanvas();
  openFlowSheet(id);
}

function connectCanvasTarget(targetId) {
  if (!pendingConnection || !currentFlow) return false;
  const {source, output} = pendingConnection;
  if (source === targetId || currentFlow.connections.some(edge => edge.source === source && edge.output === output)) {
    flowError("That output is already connected or cannot connect to itself.");
    pendingConnection = null;
    renderFlowCanvas();
    return true;
  }
  pendingConnection = null;
  mutateFlow(flow => flow.connections.push({source, target: targetId, output}));
  document.querySelector("#flow-interaction").textContent = "Nodes connected. Drag to arrange, or tap an output dot to continue.";
  return true;
}

function renderFlowEditor() {
  if (!flowUI || !currentFlow) return;
  document.querySelector("#flow-editor").hidden = false;
  document.querySelector("#flow-name").value = currentFlow.name ?? "";
  document.querySelector("#flow-name").onchange = () => mutateFlow(flow => { flow.name = document.querySelector("#flow-name").value.trim(); });
  document.querySelector("#flow-declarations").textContent =
    Object.hasOwn(currentFlow, "engine") || Object.hasOwn(currentFlow, "job")
      ? `Restrictive declarations: ${[
        currentFlow.engine && `engine=${currentFlow.engine}`, currentFlow.job && `job=${currentFlow.job}`
      ].filter(Boolean).join(", ")}. These do not authorize non-legal routing.`
      : "No flow-level declarations. Absence of declarations does not authorize non-legal routing.";
  const addKind = document.querySelector("#flow-add-kind");
  const previousKind = addKind.value;
  const available = flowKinds.filter(kind => !kind.startsWith("trigger_") ||
    !currentFlow.nodes.some(node => node.kind.startsWith("trigger_")));
  renderSelect(addKind, available, available.includes(previousKind) ? previousKind : available[0]);
  renderFlowCanvas();
  if (selectedNodeId) {
    const sheet = document.querySelector("#flow-sheet");
    if (!sheet.hidden) openFlowSheet(selectedNodeId);
  }
  document.querySelector("#flow-undo").disabled = flowUndo.length === 0 || flowRunInFlight;
  document.querySelector("#flow-redo").disabled = flowRedo.length === 0 || flowRunInFlight;
  document.querySelector("#flow-delete").disabled = !savedFlow || flowRunInFlight || sample.checked;
  document.querySelector("#flow-add-node").disabled = flowRunInFlight;
  validateAndShow();
  renderFlowList();
}

function initializeCanvasGestures() {
  const svg = document.querySelector("#flow-canvas");
  const distance = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
  const midpoint = (a, b) => ({x: (a.x + b.x) / 2, y: (a.y + b.y) / 2});
  svg.addEventListener("pointerdown", event => {
    if (flowRunInFlight) return;
    svg.setPointerCapture?.(event.pointerId);
    canvasPointers.set(event.pointerId, {x: event.clientX, y: event.clientY});
    if (canvasPointers.size === 2) {
      clearTimeout(longPressTimer);
      canvasDrag = null;
      canvasPan = null;
      if (gestureMoved || longPressTriggered) {
        setTimeout(() => {
          gestureMoved = false;
          longPressTriggered = false;
        }, 300);
      }
      const points = [...canvasPointers.values()];
      canvasPinch = {dist: distance(points[0], points[1]), mid: midpoint(points[0], points[1]),
        view: {...canvasView}};
      gestureMoved = true;
      return;
    }
    gestureMoved = false;
    const group = event.target.closest?.(".flow-canvas-node");
    if (group) {
      const node = flowNodeById(group.dataset.nodeId);
      const p = nodeCanvasPosition(node);
      const pointer = canvasPoint(event);
      canvasDrag = {pointerId: event.pointerId, id: node.id, offsetX: pointer.x - p.x,
        offsetY: pointer.y - p.y, original: cloneFlow(currentFlow), start: {x: event.clientX, y: event.clientY}};
      longPressTriggered = false;
      longPressTimer = setTimeout(() => {
        longPressTriggered = true;
        openFlowSheet(node.id);
      }, 650);
    } else {
      const point = canvasPoint(event);
      canvasPan = {pointerId: event.pointerId, start: {x: event.clientX, y: event.clientY},
        view: {...canvasView}, point};
    }
  });
  svg.addEventListener("pointermove", event => {
    if (!canvasPointers.has(event.pointerId)) return;
    canvasPointers.set(event.pointerId, {x: event.clientX, y: event.clientY});
    if (canvasPointers.size >= 2 && canvasPinch) {
      const points = [...canvasPointers.values()];
      const mid = midpoint(points[0], points[1]);
      const scale = Math.min(3.5, Math.max(.35, distance(points[0], points[1]) / Math.max(1, canvasPinch.dist)));
      const view = canvasPinch.view;
      canvasView.w = Math.min(2000, Math.max(200, view.w / scale));
      canvasView.h = view.h * canvasView.w / view.w;
      const rect = svg.getBoundingClientRect();
      const screenScale = Math.min(rect.width / view.w, rect.height / view.h);
      canvasView.x = view.x + (canvasPinch.mid.x - mid.x) / screenScale;
      canvasView.y = view.y + (canvasPinch.mid.y - mid.y) / screenScale;
      renderFlowCanvas();
      return;
    }
    if (canvasDrag?.pointerId === event.pointerId) {
      if (Math.hypot(event.clientX - canvasDrag.start.x, event.clientY - canvasDrag.start.y) > 5) {
        clearTimeout(longPressTimer);
        gestureMoved = true;
      }
      if (!gestureMoved || longPressTriggered) return;
      const point = canvasPoint(event);
      const node = flowNodeById(canvasDrag.id);
      node.position.x = Math.round((point.x - canvasDrag.offsetX - 100) / 220 * 100) / 100;
      node.position.y = Math.round((point.y - canvasDrag.offsetY - 60) / 150 * 100) / 100;
      renderFlowCanvas();
    } else if (canvasPan?.pointerId === event.pointerId) {
      const rect = svg.getBoundingClientRect();
      const dx = event.clientX - canvasPan.start.x;
      const dy = event.clientY - canvasPan.start.y;
      if (Math.hypot(dx, dy) > 3) gestureMoved = true;
      const screenScale = Math.min(rect.width / canvasPan.view.w, rect.height / canvasPan.view.h);
      canvasView.x = canvasPan.view.x - dx / screenScale;
      canvasView.y = canvasPan.view.y - dy / screenScale;
      renderFlowCanvas();
    }
  });
  svg.addEventListener("pointerup", event => {
    clearTimeout(longPressTimer);
    if (canvasDrag?.pointerId === event.pointerId && gestureMoved && !longPressTriggered) {
      flowUndo.push(canvasDrag.original);
      if (flowUndo.length > 50) flowUndo.shift();
      flowRedo = [];
      validateAndShow();
      renderFlowList();
    }
    canvasPointers.delete(event.pointerId);
    if (canvasPointers.size < 2) canvasPinch = null;
    canvasDrag = null;
    canvasPan = null;
  });
  svg.addEventListener("pointercancel", () => {
    clearTimeout(longPressTimer);
    canvasPointers.clear();
    canvasDrag = null;
    canvasPan = null;
    canvasPinch = null;
  });
  svg.addEventListener("click", event => {
    if (gestureMoved || longPressTriggered) {
      gestureMoved = false;
      longPressTriggered = false;
      return;
    }
    const port = event.target.closest?.(".flow-port:not(.flow-input)");
    if (port) {
      pendingConnection = {source: port.dataset.source, output: port.dataset.output};
      document.querySelector("#flow-interaction").textContent =
        `Output “${port.dataset.output}” selected. Tap a target node to complete the connection.`;
      renderFlowCanvas();
      return;
    }
    const group = event.target.closest?.(".flow-canvas-node");
    if (group) {
      if (pendingConnection) connectCanvasTarget(group.dataset.nodeId);
      else openFlowSheet(group.dataset.nodeId);
    }
  });
  svg.addEventListener("keydown", event => {
    if (event.key !== "Enter" && event.key !== " ") return;
    const group = event.target.closest?.(".flow-canvas-node");
    const port = event.target.closest?.(".flow-port:not(.flow-input)");
    if (port) {
      pendingConnection = {source: port.dataset.source, output: port.dataset.output};
      document.querySelector("#flow-interaction").textContent =
        `Output “${port.dataset.output}” selected. Choose a target node.`;
      renderFlowCanvas();
    } else if (group && pendingConnection) connectCanvasTarget(group.dataset.nodeId);
    else if (group) openFlowSheet(group.dataset.nodeId);
  });
}

function utf8ByteLength(value) {
  let length = 0;
  for (const char of value) {
    const point = char.codePointAt(0);
    length += point <= 0x7f ? 1 : point <= 0x7ff ? 2 : point <= 0xffff ? 3 : 4;
  }
  return length;
}

function validCronExpression(value) {
  if (typeof value !== "string" || value !== value.trim() || value.includes("  ") ||
      /[\t\r\n]/.test(value) || value.split(" ").length !== 5) return false;
  const bounds = [[0, 59], [0, 23], [1, 31], [1, 12], [0, 7]];
  return value.split(" ").every((field, index) =>
    field.split(",").every(part => {
      const [minimum, maximum] = bounds[index];
      if (part === "*") return true;
      if (part.startsWith("*/")) {
        const step = Number(part.slice(2));
        return /^\*\/[1-9]\d*$/.test(part) && step >= minimum && step <= maximum;
      }
      const endpoints = part.split("-");
      if (endpoints.length > 2 || endpoints.some(item => !/^\d+$/.test(item))) return false;
      const numbers = endpoints.map(Number);
      return numbers.every(number => number >= minimum && number <= maximum) &&
        (numbers.length < 2 || numbers[0] <= numbers[1]);
    }));
}

function validPublicHttpsUrl(value) {
  try {
    const url = new URL(value);
    const host = url.hostname.toLowerCase();
    const labels = host.split(".");
    return url.protocol === "https:" && Boolean(host) && !url.username && !url.password &&
      !url.search && !url.hash && (url.port === "" || url.port === "443") &&
      labels.length >= 2 && labels.every(label => label && !label.startsWith("-") && !label.endsWith("-")) &&
      /^[a-z]+$/.test(labels.at(-1)) && labels.at(-1).length >= 2 &&
      !host.includes(":") && !/^\d+(?:\.\d+){3}$/.test(host) &&
      !/(?:^|\.)((localhost|local|internal|localhost\.localdomain))$/i.test(host) &&
      !labels.some(label => /^0x[0-9a-f]+$/i.test(label)) &&
      !/[{}]/.test(value) && /^\/[A-Za-z0-9._~/-]*$/.test(url.pathname) &&
      !url.pathname.includes("..") &&
      !["token", "secret", "credential", "auth"].some(word => url.pathname.toLowerCase().includes(word));
  } catch (_) {
    return false;
  }
}

function collectFlowErrors(flow) {
  const errors = [];
  if (!flow || !Array.isArray(flow.nodes) || !Array.isArray(flow.connections)) return ["Flow document is incomplete."];
  const requiredKeys = ["connections", "id", "name", "nodes", "version"];
  if (requiredKeys.some(key => !Object.hasOwn(flow, key)) ||
      Object.keys(flow).some(key => ![...requiredKeys, "engine", "job"].includes(key))) {
    errors.push("Flow document has unsupported fields.");
  }
  if ((Object.hasOwn(flow, "engine") && flow.engine !== "legal-engine") ||
      (Object.hasOwn(flow, "job") && flow.job !== "legal")) {
    errors.push("Flow declarations must be legal-engine or legal when present.");
  }
  if (typeof flow.id !== "string" || !flow.id.trim() || flow.id.length > 128 ||
      /[\u0000-\u001f\u007f]/.test(flow.id)) errors.push("Flow ID is invalid.");
  if (typeof flow.name !== "string" || !flow.name.trim() || flow.name.length > 120 ||
      /[\u0000-\u001f\u007f]/.test(flow.name)) errors.push("Enter a flow name of 1–120 characters.");
  if (flow.version !== "flow/1") errors.push("Unsupported flow version.");
  if (!flow.nodes.length || flow.nodes.length > 100) errors.push("A flow must have 1–100 nodes.");
  const ids = new Set();
  for (const node of flow.nodes) {
    if (node && Object.keys(node).sort().join(",") !== "config,id,kind,position") {
      errors.push("Node document has unsupported fields.");
    }
    if (!node || typeof node.id !== "string" || !/^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$/.test(node.id) || ids.has(node.id)) {
      errors.push("Node IDs must be non-empty and unique.");
      continue;
    }
    ids.add(node.id);
    if (!flowKinds.includes(node.kind)) {
      errors.push("A node kind is unsupported.");
      continue;
    }
    if (!node.position || Object.keys(node.position).sort().join(",") !== "x,y" ||
        !Number.isFinite(node.position.x) || !Number.isFinite(node.position.y)) {
      errors.push("Node positions must contain finite x and y coordinates.");
    }
    const config = node.config;
    if (!config || typeof config !== "object" || Array.isArray(config) || !configKeysValid(node)) {
      errors.push("A node configuration contains unsupported fields.");
      continue;
    }
    if (node.kind === "trigger_schedule" &&
        (!validCronExpression(config.cron) || config.timezone !== "UTC")) {
      errors.push("Schedule triggers require a five-field cron expression and UTC timezone.");
    }
    if (node.kind === "trigger_webhook" &&
        (typeof config.path !== "string" || !config.path.startsWith("/") || config.path.startsWith("//") ||
         !/^\/[A-Za-z0-9/_-]{1,99}$/.test(config.path) || config.path.includes("..") ||
         ["token", "secret", "credential", "auth"].some(word => config.path.toLowerCase().includes(word)) ||
         !["GET", "POST"].includes(config.method))) {
      errors.push("Webhook triggers require a static path and GET or POST method.");
    }
    if (node.kind === "trigger_github_label" &&
        (typeof config.repository !== "string" || !/^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/.test(config.repository) ||
         typeof config.label !== "string" || !config.label.trim() || config.label.length > 100 ||
         /[\u0000-\u001f\u007f]/.test(config.label))) {
      errors.push("GitHub label triggers require an owner/repository and a label.");
    }
    if (node.kind === "trigger_folder_drop" && !["inbox", "uploads"].includes(config.folder)) {
      errors.push("Folder-drop triggers must use an allowlisted logical folder.");
    }
    if (node.kind === "trigger_phone_state" && (config.charging !== true || config.wifi !== true)) {
      errors.push("Phone-state triggers require both charging and Wi-Fi.");
    }
    if (node.kind === "lane_select" &&
        (typeof config.lane !== "string" || !config.lane.trim() || config.lane.length > 128 ||
         /[\u0000-\u001f\u007f]/.test(config.lane) || !envelopeKinds.includes(config.kind) ||
         (flowLaneNames !== null && !flowLaneNames.includes(config.lane)) ||
         !["public", "kid", "micah"].includes(config.privacy ?? "public") ||
         !["any", "panel", "phone", "laptop"].includes(config.target ?? "any") ||
         ((config.privacy ?? "public") === "kid" && (config.target ?? "any") !== "laptop"))) {
      errors.push("Lane selection must use a registered lane and supported task policy.");
    }
    if (node.kind === "task" && (!envelopeKinds.includes(config.kind) ||
        !config.payload || typeof config.payload !== "object" || Array.isArray(config.payload) ||
        Object.keys(config.payload).length !== 1 || typeof config.payload.prompt !== "string" ||
        !config.payload.prompt.trim() || utf8ByteLength(config.payload.prompt) > 64 * 1024 ||
        /[\u0000-\u001f\u007f]/.test(config.payload.prompt) ||
        !["public", "kid", "micah"].includes(config.privacy ?? "public") ||
        !["any", "panel", "phone", "laptop"].includes(config.target ?? "any") ||
        ((config.privacy ?? "public") === "kid" && (config.target ?? "any") !== "laptop") ||
        !["none", "panel", "micah"].includes(config.approval ?? "none"))) {
      errors.push("Task settings are incomplete or unsupported.");
    }
    if (node.kind === "task" &&
        ((Object.hasOwn(config, "engine") && config.engine !== "legal-engine") ||
         (Object.hasOwn(config, "job") && config.job !== "legal"))) {
      errors.push("Task declarations must be legal-engine or legal when present.");
    }
    if (node.kind === "http_request") {
      if (config.method !== "GET" || !validPublicHttpsUrl(config.url)) {
        errors.push("HTTP requests must use a static HTTPS URL and GET method; the server checks destination safety.");
      }
    }
    if (node.kind === "check") {
      const validKind = envelopeKinds.includes(config.kind);
      const validField = ["status", "passed"].includes(config.field);
      const valueValid = config.operator === "exists" ? !Object.prototype.hasOwnProperty.call(config, "value") :
        config.operator === "equals" && (config.field === "status"
          ? ["success", "failed"].includes(config.value)
          : config.field === "passed" && typeof config.value === "boolean");
      if (!validKind || !validField || !["exists", "equals"].includes(config.operator) || !valueValid) {
        errors.push("Check nodes require a supported kind, field, operator and value.");
      }
    }
    if (node.kind === "if" &&
        (!["status", "passed"].includes(config.field) ||
         (config.field === "status" ? !["success", "failed"].includes(config.equals) :
           typeof config.equals !== "boolean"))) {
      errors.push("If nodes require a supported status or passed value.");
    }
    if (node.kind === "parallel" &&
        (!Array.isArray(config.branches) || config.branches.length < 2 || config.branches.length > 8 ||
         config.branches.some(value => typeof value !== "string" || !/^[A-Za-z0-9_-]{1,32}$/.test(value)) ||
         new Set(config.branches).size !== config.branches.length)) {
      errors.push("Parallel nodes need 2–8 unique branch labels.");
    }
    if (node.kind === "join" && (!Number.isInteger(config.branches) || config.branches < 2 || config.branches > 8)) {
      errors.push("Join nodes need a branch count from 2 to 8.");
    }
    if (node.kind === "approval" && !["panel", "micah"].includes(config.approval)) {
      errors.push("Approval settings must select panel or Micah.");
    }
    if (node.kind === "retry" && (!Number.isInteger(config.max_attempts) ||
        config.max_attempts < 1 || config.max_attempts > 5)) {
      errors.push("Retry attempts must be an integer from 1 to 5.");
    }
    if (node.kind === "output" && !envelopeKinds.includes(config.kind)) {
      errors.push("Output nodes require a supported envelope kind.");
    }
  }
  const triggerKinds = ["trigger_manual", "trigger_schedule", "trigger_webhook",
    "trigger_github_label", "trigger_folder_drop", "trigger_phone_state"];
  const triggers = flow.nodes.filter(node => triggerKinds.includes(node.kind));
  if (triggers.length !== 1) errors.push("A flow must have exactly one supported trigger.");
  const outgoing = new Map(flow.nodes.map(node => [node.id, []]));
  const incoming = new Map(flow.nodes.map(node => [node.id, []]));
  const outputEdges = new Set();
  for (const edge of flow.connections) {
    if (!edge || Object.keys(edge).sort().join(",") !== "output,source,target" ||
        !ids.has(edge.source) || !ids.has(edge.target)) {
      errors.push("Every connection must reference existing nodes.");
      continue;
    }
    const sourceNode = flowNodeByIdIn(flow, edge.source);
    if (!nodeOutputNames(sourceNode).includes(edge.output)) {
      errors.push("A connection uses an unsupported output.");
    }
    const unique = `${edge.source}\u0000${edge.output}`;
    if (outputEdges.has(unique)) errors.push("Each output may have only one connection.");
    outputEdges.add(unique);
    outgoing.get(edge.source).push(edge);
    incoming.get(edge.target).push(edge);
  }
  const sinkKinds = ["output", "merge", "publish"];
  for (const node of flow.nodes) {
    const edges = outgoing.get(node.id) ?? [];
    const expected = nodeOutputNames(node);
    if (!sinkKinds.includes(node.kind) && !edges.length) errors.push("Every non-sink node must connect all outputs.");
    if (node.kind === "output" && edges.length) errors.push("Output nodes must be terminal sinks.");
    if (edges.length && expected.some(output => !edges.some(edge => edge.output === output))) {
      errors.push("Connect every output on non-sink nodes.");
    }
    if (node.kind === "join" && (incoming.get(node.id) ?? []).length !== node.config.branches) {
      errors.push("Join inputs must match the configured branch count.");
    }
  }
  if (triggers.length === 1) {
    if ((incoming.get(triggers[0].id) ?? []).length) errors.push("Trigger nodes cannot have incoming connections.");
    const reachable = new Set();
    const visit = id => {
      if (reachable.has(id)) return;
      reachable.add(id);
      for (const edge of outgoing.get(id) ?? []) visit(edge.target);
    };
    visit(triggers[0].id);
    if (reachable.size !== flow.nodes.length) errors.push("Every node must be reachable from the trigger.");
    const indegree = new Map(flow.nodes.map(node => [node.id, 0]));
    for (const node of flow.nodes) {
      for (const edge of outgoing.get(node.id) ?? []) {
        if (node.kind === "retry" && edge.output === "retry") continue;
        indegree.set(edge.target, indegree.get(edge.target) + 1);
      }
    }
    const queue = [...indegree].filter(([, degree]) => degree === 0).map(([id]) => id);
    let visited = 0;
    while (queue.length) {
      const id = queue.shift();
      visited += 1;
      for (const edge of outgoing.get(id) ?? []) {
        if (flowNodeByIdIn(flow, id)?.kind === "retry" && edge.output === "retry") continue;
        indegree.set(edge.target, indegree.get(edge.target) - 1);
        if (indegree.get(edge.target) === 0) queue.push(edge.target);
      }
    }
    if (visited !== flow.nodes.length) errors.push("Cycles must pass through a bounded retry output.");
    const sinks = flow.nodes.filter(node => sinkKinds.includes(node.kind)).map(node => node.id);
    const canReachSink = new Set(sinks);
    let added = true;
    while (added) {
      added = false;
      for (const edge of flow.connections) {
        if (canReachSink.has(edge.target) && !canReachSink.has(edge.source)) {
          canReachSink.add(edge.source);
          added = true;
        }
      }
    }
    if (canReachSink.size !== flow.nodes.length) errors.push("Every path must reach an output, merge or publish sink.");
    for (const node of flow.nodes.filter(item => item.kind === "lane_select")) {
      const selected = (outgoing.get(node.id) ?? []).find(edge => edge.output === "selected");
      const selectedTask = selected && flowNodeByIdIn(flow, selected.target);
      if (!selectedTask || selectedTask.kind !== "task" ||
          selectedTask.config.kind !== node.config.kind ||
          (selectedTask.config.privacy ?? "public") !== (node.config.privacy ?? "public") ||
          (selectedTask.config.target ?? "any") !== (node.config.target ?? "any")) {
        errors.push("Lane selection must connect directly to a matching task node.");
      }
    }
    const reachesEffectWithoutApproval = targetId => {
      const todo = [triggers[0].id];
      const seen = new Set();
      while (todo.length) {
        const id = todo.pop();
        if (id === targetId) return true;
        if (seen.has(id)) continue;
        seen.add(id);
        for (const edge of outgoing.get(id) ?? []) {
          if (flowNodeByIdIn(flow, id)?.kind === "approval" && edge.output === "approved") continue;
          todo.push(edge.target);
        }
      }
      return false;
    };
    for (const node of flow.nodes.filter(item => ["merge", "publish"].includes(item.kind))) {
      if (reachesEffectWithoutApproval(node.id)) {
        errors.push("Merge and publish require the approved output on every path.");
      }
    }
  }
  return [...new Set(errors)];
}

function flowNodeByIdIn(flow, id) {
  return flow.nodes.find(node => node.id === id);
}

function validateAndShow() {
  if (!currentFlow) return [];
  const errors = collectFlowErrors(currentFlow);
  if (flowInvalidForm) errors.unshift("Correct invalid configuration input before saving.");
  flowValidation(errors.length ? errors.join(" ") : flowImportNeedsReview
    ? "Review imported unsupported items and save this flow again before running."
    :
    "Client checks pass. The server remains authoritative for full graph and policy validation.");
  const save = document.querySelector("#flow-save");
  const run = document.querySelector("#flow-run");
  if (save) save.disabled = errors.length > 0 || sample.checked || flowRunInFlight;
  if (run) run.disabled = errors.length > 0 || sample.checked || !savedFlow || flowRunInFlight || flowImportNeedsReview;
  return errors;
}

function mutateFlow(update) {
  if (!currentFlow || flowRunInFlight) return;
  pendingRunKey = null;
  pendingRunSignature = null;
  flowUndo.push(cloneFlow(currentFlow));
  if (flowUndo.length > 50) flowUndo.shift();
  flowRedo = [];
  update(currentFlow);
  renderFlowEditor();
}

async function loadFlow(id) {
  if (flowRunInFlight) return;
  try {
    const data = await flowRequest(`/v1/flows/${encodeURIComponent(id)}`);
    const loaded = data.flow;
    if (!loaded || typeof loaded !== "object") throw new Error("Could not load flow.");
    currentFlow = cloneFlow(loaded);
    currentFlowRuns = [];
    selectedFlowRun = null;
    selectedFlowRunId = null;
    fitCanvasToFlow();
    savedFlow = true;
    flowImportNeedsReview = false;
    selectedNodeId = null;
    selectedEdgeIndex = -1;
    pendingConnection = null;
    document.querySelector("#flow-sheet").hidden = true;
    flowUndo = [];
    flowRedo = [];
    flowInvalidForm = false;
    document.querySelector("#flow-editor").hidden = false;
    document.querySelector("#flow-runs").replaceChildren();
    renderFlowEditor();
    await refreshFlowRuns();
    flowError("Flow loaded.");
  } catch (error) {
    flowError(error.message.startsWith("Enter ") ? error.message : "Could not load flow.");
  }
}

async function saveFlow() {
  if (!currentFlow || flowRunInFlight) return;
  if (sample.checked) {
    flowError("Flows cannot be saved in sample mode.");
    return;
  }
  const errors = validateAndShow();
  if (errors.length) return;
  try {
    const flow = cloneFlow(currentFlow);
    const data = await flowRequest(savedFlow ? `/v1/flows/${encodeURIComponent(flow.id)}` : "/v1/flows", {
      method: savedFlow ? "PUT" : "POST", body: flow
    });
    currentFlow = cloneFlow(data.flow ?? flow);
    savedFlow = true;
    flowImportNeedsReview = false;
    flowUndo = [];
    flowRedo = [];
    await refreshFlowList();
    renderFlowEditor();
    flowError("Flow saved.");
  } catch (error) {
    flowError(error.message.startsWith("Enter ") ? error.message : error.message);
  }
}

function undoFlow(undo, redo) {
  if (!currentFlow || !undo.length || flowRunInFlight) return;
  redo.push(cloneFlow(currentFlow));
  currentFlow = undo.pop();
  flowInvalidForm = false;
  renderFlowEditor();
}

async function deleteFlow() {
  if (!currentFlow || !savedFlow || sample.checked || flowRunInFlight) return;
  if (!globalThis.confirm("Delete this saved flow? This cannot be undone.")) return;
  try {
    await flowRequest(`/v1/flows/${encodeURIComponent(currentFlow.id)}`, {method: "DELETE"});
    currentFlow = null;
    currentFlowRuns = [];
    selectedFlowRun = null;
    selectedFlowRunId = null;
    savedFlow = false;
    flowImportNeedsReview = false;
    selectedNodeId = null;
    selectedEdgeIndex = -1;
    pendingConnection = null;
    flowUndo = [];
    flowRedo = [];
    document.querySelector("#flow-editor").hidden = true;
    await refreshFlowList();
    flowError("Flow deleted.");
  } catch (error) {
    flowError(error.message.startsWith("Enter ") ? error.message : "Could not delete flow.");
  }
}

async function runFlow() {
  if (!currentFlow || !savedFlow || sample.checked || flowRunInFlight || validateAndShow().length) return;
  flowRunInFlight = true;
  for (const id of ["flow-save", "flow-delete", "flow-add-node", "flow-undo", "flow-redo"]) {
    document.querySelector(`#${id}`).disabled = true;
  }
  validateAndShow();
  const signature = JSON.stringify(currentFlow);
  if (!pendingRunKey || pendingRunSignature !== signature) {
    pendingRunKey = newFlowId();
    pendingRunSignature = signature;
  }
  try {
    await flowRequest(`/v1/flows/${encodeURIComponent(currentFlow.id)}/run`, {
      method: "POST", body: {}, headers: {"Idempotency-Key": pendingRunKey}
    });
    pendingRunKey = null;
    pendingRunSignature = null;
    flowError("Run requested. Check recent run state below.");
    await refreshFlowRuns();
  } catch (error) {
    flowError(error.message.startsWith("Enter ") ? error.message :
      error.status === 503 ? "Execution unavailable: this server has no configured flow runner." :
        "Flow run could not be started.");
  } finally {
    flowRunInFlight = false;
    renderFlowEditor();
  }
}

function renderFlowRuns() {
  const root = document.querySelector("#flow-runs");
  root.replaceChildren();
  if (!currentFlowRuns.length) {
    root.append(element("p", "No recorded runs."));
    selectedFlowRun = null;
    renderFlowCanvas();
    return;
  }
  const list = element("div", undefined, "flow-run-list");
  for (const run of currentFlowRuns) {
    const button = element("button", `${run.run_id} — ${run.status ?? "unknown"}`,
      "flow-run-select");
    button.type = "button";
    button.setAttribute("aria-pressed", String(run.run_id === selectedFlowRunId));
    button.addEventListener("click", () => {
      selectedFlowRunId = run.run_id;
      selectedFlowRun = run;
      renderFlowRuns();
    });
    list.append(button);
  }
  root.append(list);
  selectedFlowRun = currentFlowRuns.find(run => run.run_id === selectedFlowRunId) ??
    currentFlowRuns[0];
  selectedFlowRunId = selectedFlowRun.run_id;
  const details = element("section", undefined, "flow-run-details");
  details.append(element("h4", `Run ${selectedFlowRun.run_id}`));
  details.append(element("p", `State: ${selectedFlowRun.status ?? "unknown"}`));
  const currentNode = selectedFlowRun.waiting_node ?? selectedFlowRun.node_id;
  if (currentNode) details.append(element("p", `Current node: ${currentNode}`));
  if (selectedFlowRun.updated) details.append(element("p", `Updated: ${selectedFlowRun.updated}`));
  const nodes = Array.isArray(selectedFlowRun.nodes) ? selectedFlowRun.nodes : [];
  for (const node of nodes) {
    details.append(element("p",
      `${node.node_id} (${node.kind}): ${flowRunNodeNeedsApproval(selectedFlowRun, node) ? "approval required" :
        `${node.state}${node.output ? ` — ${node.output}` : ""}`}`));
  }
  const approvalPending = selectedFlowRun.status === "needs_approval" ||
    nodes.some(node => flowRunNodeNeedsApproval(selectedFlowRun, node));
  if (approvalPending) {
    const approvalNode = nodes.find(node => selectedFlowRun.status === "needs_approval" &&
      node.state === "waiting" && node.node_id === currentNode &&
      typeof node.job_id === "string" &&
      /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(node.job_id));
    const approval = element("div", undefined, "flow-run-approval");
    approval.append(element("p", approvalNode && decidedFlowJobs.has(approvalNode.job_id) ?
      "A decision was recorded for this job; waiting for updated run state." : approvalNode ?
      `Approval is required for node ${approvalNode.node_id}. Verification is required; a decision does not mean execution completed.` :
      "Approval is required, but no current controller job is available for a decision.", "status-attention"));
    if (approvalNode && !decidedFlowJobs.has(approvalNode.job_id)) {
      const actions = element("div", undefined, "actions");
      const runId = selectedFlowRun.run_id;
      for (const action of ["approve", "decline"]) {
        const button = element("button", action === "approve" ? "Approve" : "Decline");
        button.type = "button";
        button.disabled = sample.checked || flowDecisionInFlight;
        button.addEventListener("click", () => decideFlowApproval(
          runId, approvalNode.node_id, approvalNode.job_id, action));
        actions.append(button);
      }
      approval.append(actions);
    }
    details.append(approval);
  }
  root.append(details);
  renderFlowCanvas();
}

async function decideFlowApproval(runId, nodeId, jobId, action) {
  if (sample.checked || flowDecisionInFlight || decidedFlowJobs.has(jobId) ||
      !["approve", "decline"].includes(action)) return;
  const active = selectedFlowRun;
  if (active?.run_id !== runId || active.status !== "needs_approval" ||
      (active.waiting_node ?? active.node_id) !== nodeId ||
      !active.nodes?.some(node => node.node_id === nodeId && node.state === "waiting" &&
        node.job_id === jobId)) return;
  if (!token.value) {
    flowError("Enter the paired write token on the Approvals screen first.");
    return;
  }
  flowDecisionInFlight = true;
  renderFlowRuns();
  try {
    const response = await fetch(`/v1/approvals/${encodeURIComponent(jobId)}`, {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-Panel-Token": token.value},
      body: JSON.stringify({action})
    });
    if (response.status === 403) {
      flowError("Approval was not verified. No decision was recorded.");
    } else if (!response.ok) {
      flowError("Approval decision failed or is no longer pending. Check run state before retrying.");
    } else {
      decidedFlowJobs.add(jobId);
      flowError("Decision recorded. Execution has not been confirmed; check run state.");
    }
    await refreshFlowRuns();
  } catch (_) {
    flowError("Approval outcome is unknown. Check run state before retrying.");
    await refreshFlowRuns();
  } finally {
    flowDecisionInFlight = false;
    renderFlowRuns();
  }
}

async function refreshFlowRuns() {
  if (!currentFlow || !savedFlow || sample.checked) return;
  try {
    const data = await flowRequest(`/v1/flows/${encodeURIComponent(currentFlow.id)}/runs`);
    const runs = Array.isArray(data) ? data : Array.isArray(data?.runs) ? data.runs : [];
    currentFlowRuns = runs.filter(run => run && typeof run === "object" &&
      typeof run.run_id === "string" && /^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$/.test(run.run_id));
    renderFlowRuns();
  } catch (_) {
    currentFlowRuns = [];
    selectedFlowRun = null;
    selectedFlowRunId = null;
    document.querySelector("#flow-runs").replaceChildren(element("p", "Run state unavailable."));
    renderFlowCanvas();
  }
}

async function importN8n() {
  if (flowRunInFlight) return;
  const fileInput = document.querySelector("#flow-import-file");
  const file = fileInput.files?.[0];
  if (!file) {
    flowError("Choose an n8n workflow JSON file to import.");
    return;
  }
  if (sample.checked) {
    flowError("n8n import is unavailable in sample mode.");
    return;
  }
  if (Number.isFinite(file.size) && file.size > 512 * 1024) {
    flowError("Import file is too large (maximum 512 KiB).");
    return;
  }
  try {
    const workflow = JSON.parse(await file.text());
    if (!workflow || typeof workflow !== "object" || Array.isArray(workflow) ||
        !Array.isArray(workflow.nodes) || !workflow.connections ||
        typeof workflow.connections !== "object") throw new Error("invalid import");
    const data = await flowRequest("/v1/flows/import-n8n", {method: "POST", body: workflow});
    const imported = data.flow;
    if (!data.saved || !isFlowDocument(imported)) throw new Error("invalid import response");
    currentFlow = cloneFlow(imported);
    currentFlowRuns = [];
    selectedFlowRun = null;
    selectedFlowRunId = null;
    fitCanvasToFlow();
    savedFlow = true;
    flowImportNeedsReview = Array.isArray(data.unmapped) && data.unmapped.length > 0;
    selectedNodeId = null;
    selectedEdgeIndex = -1;
    pendingConnection = null;
    document.querySelector("#flow-sheet").hidden = true;
    flowUndo = [];
    flowRedo = [];
    flowInvalidForm = false;
    renderFlowEditor();
    await refreshFlowList();
    await refreshFlowRuns();
    const unmapped = safeUnmappedItems(data.unmapped);
    const details = unmapped.map(item => `${item.type}${item.id ? ` (id ${item.id})` : ""}`);
    flowError(details.length ?
      `Imported with unmapped node types: ${details.slice(0, 5).join(", ")}. Review before running.` :
      "n8n workflow imported. Review and validate it before running.");
    fileInput.value = "";
  } catch (error) {
    if (error.status === 422) {
      if (error.draft) {
        currentFlow = cloneFlow(error.draft);
        currentFlowRuns = [];
        selectedFlowRun = null;
        selectedFlowRunId = null;
        fitCanvasToFlow();
        savedFlow = false;
        flowImportNeedsReview = true;
        selectedNodeId = null;
        selectedEdgeIndex = -1;
        pendingConnection = null;
        document.querySelector("#flow-sheet").hidden = true;
        flowUndo = [];
        flowRedo = [];
        flowInvalidForm = false;
        renderFlowEditor();
        document.querySelector("#flow-runs").replaceChildren(element("p", "Partial import is an unsaved draft; inspect validation before saving."));
      }
      flowError(error.message);
      fileInput.value = "";
      return;
    }
    flowError(error.message.startsWith("Enter ") ? error.message :
      "Import failed. Check the file and server validation; private workflow contents are not shown here.");
  }
}

function exportFlow() {
  if (!currentFlow) return;
  try {
    const blob = new Blob([JSON.stringify(currentFlow, null, 2)], {type: "application/json"});
    const url = URL.createObjectURL(blob);
    const link = document.querySelector("#flow-download");
    const safeName = String(currentFlow.name ?? "flow").replace(/[^A-Za-z0-9_-]+/g, "-").slice(0, 80) || "flow";
    link.href = url;
    link.download = `${safeName}.json`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    flowError("Flow JSON exported to your device. The download may contain sensitive settings.");
  } catch (_) {
    flowError("Could not export flow JSON.");
  }
}

function loadStarterDraft(flow) {
  currentFlow = flow;
  currentFlowRuns = [];
  selectedFlowRun = null;
  selectedFlowRunId = null;
  fitCanvasToFlow();
  savedFlow = false;
  flowImportNeedsReview = false;
  selectedNodeId = null;
  selectedEdgeIndex = -1;
  pendingConnection = null;
  document.querySelector("#flow-sheet").hidden = true;
  flowUndo = [];
  flowRedo = [];
  flowInvalidForm = false;
  document.querySelector("#flow-runs").replaceChildren(element("p", "Save the starter before running it."));
  renderFlowEditor();
}

async function loadStarterFile() {
  if (flowRunInFlight) return;
  const input = document.querySelector("#flow-starter-file");
  const file = input.files?.[0];
  if (!file) {
    flowError("Choose a Flow/1 starter JSON file.");
    return;
  }
  if (Number.isFinite(file.size) && file.size > 512 * 1024) {
    flowError("Starter file is too large (maximum 512 KiB).");
    return;
  }
  const previous = currentFlow;
  const signature = previous && JSON.stringify(previous);
  try {
    const flow = JSON.parse(await file.text());
    if (flowRunInFlight || currentFlow !== previous ||
        (previous && JSON.stringify(previous) !== signature)) {
      flowError("Editor changed while the starter was loading; no draft was replaced.");
      return;
    }
    if (!isFlowDocument(flow) || flow.nodes.length < 1 || flow.nodes.length > 100 ||
        flow.connections.length > 2000 ||
        flow.nodes.some(node => !node.position || !Number.isFinite(node.position.x) ||
          !Number.isFinite(node.position.y))) throw new Error("invalid starter");
    if (["starter-copilot-issue", "starter-legal-engine-build",
      "starter-phone-coding-scraping-report"].includes(flow.id)) {
      for (const node of flow.nodes) {
        node.position.x /= 220;
        node.position.y /= 150;
      }
    }
    flow.id = newFlowId();
    loadStarterDraft(flow);
    flowError("Starter loaded as an unsaved draft. Review and save it; nothing has run.");
    input.value = "";
  } catch (_) {
    flowError("Could not load starter JSON. The current editor was not changed.");
  }
}

if (flowUI) {
  document.querySelector("#flow-refresh").addEventListener("click", refreshFlowList);
  document.querySelector("#flow-search").addEventListener("input", renderFlowList);
  document.querySelector("#flow-starter").addEventListener("click", () => {
    if (flowRunInFlight) return;
    loadStarterDraft(starterFlow());
    flowError("Starter loaded: manual trigger → output sink. Add nodes and edit before saving or running.");
  });
  document.querySelector("#flow-starter-file-load").addEventListener("click", loadStarterFile);
  document.querySelector("#flow-save").addEventListener("click", saveFlow);
  document.querySelector("#flow-run").addEventListener("click", runFlow);
  document.querySelector("#flow-export").addEventListener("click", exportFlow);
  document.querySelector("#flow-delete").addEventListener("click", deleteFlow);
  document.querySelector("#flow-undo").addEventListener("click", () => undoFlow(flowUndo, flowRedo));
  document.querySelector("#flow-redo").addEventListener("click", () => undoFlow(flowRedo, flowUndo));
  document.querySelector("#flow-import").addEventListener("click", importN8n);
  document.querySelector("#flow-add-node").addEventListener("click", () =>
    addCanvasNode(document.querySelector("#flow-add-kind").value));
  document.querySelector("#flow-remove-edge").addEventListener("click", () => {
    if (selectedEdgeIndex < 0) return;
    const selected = selectedEdgeIndex;
    selectedEdgeIndex = -1;
    mutateFlow(flow => flow.connections.splice(selected, 1));
  });
  document.querySelector("#flow-zoom-in").addEventListener("click", () => {
    canvasView.w = Math.max(200, canvasView.w * .8);
    canvasView.h = canvasView.h * .8;
    renderFlowCanvas();
  });
  document.querySelector("#flow-zoom-out").addEventListener("click", () => {
    canvasView.w = Math.min(2000, canvasView.w * 1.25);
    canvasView.h = canvasView.h * 1.25;
    renderFlowCanvas();
  });
  document.querySelector("#flow-reset-view").addEventListener("click", () => {
    fitCanvasToFlow();
    renderFlowCanvas();
  });
  document.querySelector("#flow-sheet-close").addEventListener("click", () => {
    document.querySelector("#flow-sheet").hidden = true;
  });
  initializeCanvasGestures();
  const flowsTab = document.querySelector("#flows-tab");
  if (flowsTab) {
    flowsTab.addEventListener("click", () => {
      if (token.value && !sample.checked) refreshFlowList();
    });
  }
  token.addEventListener?.("change", () => {
    if (!token.value) {
      flowMetadata = [];
      flowLaneNames = null;
      currentFlow = null;
      savedFlow = false;
      flowUndo = [];
      flowRedo = [];
      selectedNodeId = null;
      pendingConnection = null;
      document.querySelector("#flow-editor").hidden = true;
      document.querySelector("#flow-sheet").hidden = true;
      renderFlowList();
      flowError("Enter the paired write token on the Approvals screen first.");
    } else if (!document.querySelector("#flows").hidden) refreshFlowList();
  });
  renderFlowList();
}

const events = new EventSource("/v1/events");
events.addEventListener("queue_changed", () => {
  if (!sample.checked) {
    refresh();
    if (flowUI && !document.querySelector("#flows").hidden && token.value) refreshFlowRuns();
  }
});
for (const event of ["flow_stalled", "health_changed"]) {
  events.addEventListener(event, () => { if (!sample.checked) return refresh(); });
}
events.addEventListener("flow_run_changed", () => {
  if (!sample.checked && flowUI && !document.querySelector("#flows").hidden && token.value) {
    return refreshFlowRuns();
  }
});
events.addEventListener("flow_changed", () => {
  if (!sample.checked && flowUI) {
    refreshFlowList();
    refreshFlowRuns();
  }
});
events.addEventListener("open", () => {
  if (!sample.checked) {
    refresh();
    if (flowUI && !document.querySelector("#flows").hidden && token.value) {
      refreshFlowList();
      refreshFlowRuns();
    }
  }
});
setInterval(() => {
  if (!sample.checked) {
    refresh();
    if (!document.getElementById("flows")?.hidden && token.value) {
      refreshFlowList();
      refreshFlowRuns();
    }
  }
}, 30000);
setInterval(() => {
  const activeRunStatuses = ["running", "waiting", "needs_approval"];
  if (!sample.checked && flowUI && !document.getElementById("flows")?.hidden && token.value &&
      currentFlowRuns.some(run => activeRunStatuses.includes(run.status))) {
    refreshFlowRuns();
  }
}, 5000);
refresh();
