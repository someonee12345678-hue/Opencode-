"use strict";

const screens = ["nodes", "queue", "swarm", "approvals", "usage", "logs", "morning-report",
  "projects", "bots", "fix-it", "conductor", "health", "context"];
const sources = ["nodes", "queue", "approvals", "usage", "logs", "morning-report", "lanes", "stalled"];
const sample = document.querySelector("#sample");
const connection = document.querySelector("#connection");
const token = document.querySelector("#paired");
const markRead = document.querySelector("#mark-read");
const commandForm = document.querySelector("#command-form");
const commandInput = document.querySelector("#command");
const commandStatus = document.querySelector("#command-status");
const offlineStatus = document.querySelector("#offline-status");
let reportTime = null;
let generation = 0;
let checkpoint = null;
const steeringDrafts = new Map();
const takeoverDrafts = new Map();
try {
  checkpoint = localStorage.getItem("panel-report-checkpoint");
} catch (_) {
  // The report still works for the default window without browser storage.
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
  if (name === "run") return "Flow execution unavailable — no flow API is connected.";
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

function approvalItems(content, items) {
  if (!items.length) content.append(element("p", "No approvals."));
  for (const item of [...items].sort((a, b) => priority(a) - priority(b))) {
    const container = card("Approval", {
      what: item.kind ?? "unknown",
      "who asked": item.requested_by ?? "unknown — not provided",
      "approving does": item.approval_effect ?? "unknown — not provided",
      ...item
    });
    if (item.action_status === "not_connected") container.append(element("p", "Not connected yet — action did not run.", "status-attention"));
    if (item.action_status === "failed") container.append(element("p", "Action failed or outcome unknown; check before retrying.", "status-problem"));
    if (item.audit_status === "failed") container.append(element("p", "Audit record could not be written.", "status-problem"));
    if (item.status === "pending") {
      const actions = element("div", undefined, "actions");
      for (const action of ["approve", "decline"]) {
        const button = element("button", action === "approve" ? "Approve" : "Decline");
        button.type = "button";
        button.disabled = sample.checked;
        button.addEventListener("click", () => decide(item.id, action));
        actions.append(button);
      }
      container.append(actions);
    }
    content.append(container);
  }
}

function render(name, data) {
  const content = document.querySelector(`#${name} .content`);
  content.replaceChildren();
  if (name === "nodes") showItems(content, data.nodes, "Node");
  if (name === "queue") {
    if (!data.lanes.length) content.append(element("p", "No lanes."));
    for (const lane of [...data.lanes].sort((a, b) =>
      Math.min(3, ...a.jobs.map(priority)) - Math.min(3, ...b.jobs.map(priority)))) {
      content.append(element("h3", lane.lane));
      if (!lane.jobs.length) content.append(element("p", "No items."));
      for (const job of [...lane.jobs].sort((a, b) => priority(a) - priority(b))) {
        const {control, ...values} = job;
        const container = card("Job", {...values, ...(control ? {paused: control.paused} : {})});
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
        content.append(container);
      }
    }
  }
  if (name === "approvals") {
    approvalItems(content, data.approvals);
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
      const {lane: laneName, ...values} = lane;
      const container = card(laneName, values);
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
    for (const [key, title] of [
      ["jobs_run", "Jobs run"], ["pull_requests_opened", "Pull requests opened"],
      ["scrape_results", "Scrape results"], ["failures", "Failures"], ["stalls", "Stalls"],
      ["logs", "Routing logs (last 1000 records)"]
    ]) {
      content.append(element("h3", title));
      if (data[key] === null) content.append(element("p", "Unknown — source unavailable or not recorded."));
      else showItems(content, data[key], title);
    }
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
      parent.append(container);
      const descendants = children.get(job.job_id) ?? [];
      if (descendants.length) {
        const branch = element("div", undefined, "swarm-children");
        for (const child of descendants.slice(0, 20)) showJob(child, branch);
        if (descendants.length > 20) {
          for (const child of descendants.slice(20)) suppress(child);
          branch.append(element("p", `${descendants.length - 20} additional helper(s) not shown (limit 20 per coordinator).`));
        }
        parent.append(branch);
      }
    }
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
    if (!groups.size) content.append(element("p", "No project jobs available."));
    for (const [repo, group] of groups) {
      content.append(card(repo, group.counts));
      for (const job of group.jobs) {
        const events = data.logs.logs.filter(log => log.reference === job.job_id);
        content.append(card("Job", {...job, ledger_events: events.length}));
      }
    }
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
  const results = await Promise.all(sources.map(async name => {
    let path = isSample ? `/fixtures/${name}.json` : `/v1/${name}`;
    if (!isSample && name === "morning-report" && checkpoint) {
      path += `?since=${encodeURIComponent(checkpoint)}`;
    }
    try {
      const response = await fetch(path, {cache: "no-store"});
      if (!response.ok) throw new Error(`Unable to load ${name} (${response.status}).`);
      return {name, data: await response.json(), stale: response.headers?.get("X-Panel-Offline") === "1"};
    } catch (error) {
      return {name, error};
    }
  }));
  if (current !== generation) return;
  let failed = false;
  for (const result of results) {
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
  for (const name of ["swarm", "projects", "bots", "fix-it", "conductor", "health", "context"]) {
    const needed = {swarm: ["queue", "nodes", "lanes"], projects: ["queue", "logs"], bots: ["nodes", "lanes"],
      "fix-it": ["queue", "logs", "stalled"], conductor: ["logs", "approvals"], health: [], context: []}[name];
    if (needed.some(source => !data[source])) {
      document.querySelector(`#${name} .content`).replaceChildren(element("p", "Source unavailable.", "error"));
    } else renderMission(name, data);
  }
  connection.textContent = isSample ? "Sample data — write controls are disabled." :
    results.some(result => result.stale) ? `Offline — some data is cached and may be stale.${failed ? " Some data could not be loaded." : ""}` :
    failed ? "Some data could not be loaded." : "Live data";
}

function selectScreen(name) {
  for (const button of document.querySelectorAll("nav button")) {
    if (button.dataset.tab === name) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  }
  for (const screen of screens) document.getElementById(screen).hidden = screen !== name;
}
for (const button of document.querySelectorAll("nav button")) {
  button.addEventListener("click", () => selectScreen(button.dataset.tab));
}
sample.addEventListener("change", () => {
  if (sample.checked) {
    steeringDrafts.clear();
    takeoverDrafts.clear();
  }
  else replayOffline();
  return refresh();
});
commandForm.addEventListener("submit", async event => {
  event.preventDefault();
  commandStatus.textContent = (await runCommand(commandInput.value)) ?? "";
});
token.addEventListener("change", replayOffline);
window.addEventListener("online", replayOffline);
window.addEventListener("panel-offline-queue", event => showOfflineQueue(event.detail));
replayOffline();
markRead.addEventListener("click", () => {
  if (!reportTime || sample.checked) return;
  try {
    localStorage.setItem("panel-report-checkpoint", reportTime);
    checkpoint = reportTime;
    refresh();
  } catch (_) {
    connection.textContent = "Could not save the report checkpoint in this browser.";
  }
});
const events = new EventSource("/v1/events");
events.addEventListener("queue_changed", () => { if (!sample.checked) refresh(); });
events.addEventListener("open", () => { if (!sample.checked) refresh(); });
setInterval(() => { if (!sample.checked) refresh(); }, 30000);
refresh();
