"use strict";

const screens = ["nodes", "queue", "approvals", "usage", "logs", "morning-report"];
const sample = document.querySelector("#sample");
const connection = document.querySelector("#connection");
const token = document.querySelector("#paired");
const markRead = document.querySelector("#mark-read");
let reportTime = null;
let generation = 0;
let checkpoint = null;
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

function card(title, values) {
  const container = element("article", undefined, "card");
  container.append(element("h3", title));
  const list = element("dl");
  for (const [key, value] of Object.entries(values)) {
    list.append(element("dt", key.replaceAll("_", " ")));
    const text = value === null ? "unknown" :
      typeof value === "object" ? JSON.stringify(value) : String(value);
    list.append(element("dd", text, key === "health" && value === "grey" ? "health-grey" : ""));
  }
  container.append(list);
  return container;
}

function showItems(content, items, title) {
  if (!items.length) content.append(element("p", "No items."));
  for (const item of items) content.append(card(title, item));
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

function render(name, data) {
  const content = document.querySelector(`#${name} .content`);
  content.replaceChildren();
  if (name === "nodes") showItems(content, data.nodes, "Node");
  if (name === "queue") {
    if (!data.lanes.length) content.append(element("p", "No lanes."));
    for (const lane of data.lanes) {
      content.append(element("h3", lane.lane));
      showItems(content, lane.jobs, "Job");
    }
  }
  if (name === "approvals") {
    if (!data.approvals.length) content.append(element("p", "No approvals."));
    for (const item of data.approvals) {
      const container = card("Approval", item);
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
    if (!data.lanes.length) content.append(element("p", "No items."));
    for (const lane of data.lanes) {
      if (lane.warning === "80 percent" || lane.warning === "exhausted") {
        content.append(element("p", `Warning: ${lane.lane} ${lane.warning}.`, "error"));
      }
      content.append(card("Lane", lane));
    }
  }
  if (name === "logs") showItems(content, data.logs, "Log");
  if (name === "morning-report") {
    reportTime = data.generated_at;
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
  connection.textContent = isSample ? "Sample data — approval buttons are disabled." :
    failed ? "Some data could not be loaded." : "Live data";
}

for (const button of document.querySelectorAll("nav button")) {
  button.addEventListener("click", () => {
    for (const other of document.querySelectorAll("nav button")) other.removeAttribute("aria-current");
    button.setAttribute("aria-current", "page");
    for (const name of screens) document.getElementById(name).hidden = name !== button.dataset.tab;
  });
}
sample.addEventListener("change", refresh);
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
