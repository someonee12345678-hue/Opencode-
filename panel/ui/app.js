"use strict";

const screens = ["nodes", "queue", "approvals", "usage", "logs", "morning-report"];
const sample = document.querySelector("#sample");
const connection = document.querySelector("#connection");
const token = document.querySelector("#paired");
const markRead = document.querySelector("#mark-read");
let reportTime = null;
let generation = 0;
let checkpoint = null;
const steeringDrafts = new Map();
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

async function decide(id, action) {
  if (sample.checked) return;
  if (!token.value) {
    connection.textContent = "Enter the paired write token before deciding.";
    return;
  }
  try {
    const response = await fetch(`/v1/approvals/${encodeURIComponent(id)}`, {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-Panel-Token": token.value},
      body: JSON.stringify({action})
    });
    if (!response.ok) throw new Error(`Decision failed (${response.status}).`);
    await refresh();
  } catch (error) {
    connection.textContent = error.message;
  }
}

async function controlJob(id, action, input) {
  if (sample.checked) return;
  if (!token.value) {
    connection.textContent = "Enter the paired write token before controlling a job.";
    return;
  }
  const body = {action};
  if (action === "steer") {
    if (!input.value.trim() || input.value.length > 500) {
      connection.textContent = "Enter a steering note of 1–500 characters.";
      return;
    }
    body.note = input.value;
  }
  try {
    const response = await fetch(`/v1/queue/${encodeURIComponent(id)}/control`, {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-Panel-Token": token.value},
      body: JSON.stringify(body)
    });
    if (!response.ok) throw new Error(`Job control failed (${response.status}).`);
    if (input) {
      input.value = "";
      steeringDrafts.delete(id);
    }
    await refresh();
  } catch (error) {
    connection.textContent = error.message;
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
    if (!data.approvals.length) content.append(element("p", "No approvals."));
    for (const item of [...data.approvals].sort((a, b) => priority(a) - priority(b))) {
      const container = card("Approval", {
        what: item.kind ?? "unknown",
        "who asked": item.requested_by ?? "unknown — not provided",
        "approving does": item.approval_effect ?? "unknown — not provided",
        ...item
      });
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
  }
}

async function refresh() {
  const current = ++generation;
  const isSample = sample.checked;
  markRead.disabled = isSample;
  const results = await Promise.all(screens.map(async name => {
    let path = isSample ? `/fixtures/${name}.json` : `/v1/${name}`;
    if (!isSample && name === "morning-report" && checkpoint) {
      path += `?since=${encodeURIComponent(checkpoint)}`;
    }
    try {
      const response = await fetch(path, {cache: "no-store"});
      if (!response.ok) throw new Error(`Unable to load ${name} (${response.status}).`);
      return {name, data: await response.json()};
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
      content.replaceChildren(element("p", result.error.message, "error"));
      if (result.name === "morning-report") reportTime = null;
    } else {
      render(result.name, result.data);
    }
  }
  connection.textContent = isSample ? "Sample data — write controls are disabled." :
    failed ? "Some data could not be loaded." : "Live data";
}

for (const button of document.querySelectorAll("nav button")) {
  button.addEventListener("click", () => {
    for (const other of document.querySelectorAll("nav button")) other.removeAttribute("aria-current");
    button.setAttribute("aria-current", "page");
    for (const name of screens) document.getElementById(name).hidden = name !== button.dataset.tab;
  });
}
sample.addEventListener("change", () => {
  if (sample.checked) steeringDrafts.clear();
  return refresh();
});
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
