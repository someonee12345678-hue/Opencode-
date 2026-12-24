import json
import shutil
import subprocess
import unittest
from html.parser import HTMLParser
from pathlib import Path


UI = Path(__file__).resolve().parents[1] / "ui"
SCREENS = ["nodes", "queue", "swarm", "approvals", "usage", "logs", "morning-report",
           "projects", "bots", "fix-it", "conductor", "health", "context", "flows"]


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tabs = []
        self.sections = []
        self.resources = []
        self.labels = {}
        self.ids = set()
        self.dialogs = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag == "label" and "for" in attrs:
            self.labels[attrs["for"]] = True
        if tag == "dialog" and attrs.get("id"):
            self.dialogs[attrs["id"]] = attrs
        if tag == "button" and "data-tab" in attrs:
            self.tabs.append(attrs["data-tab"])
        if tag == "section":
            self.sections.append(attrs.get("id"))
        for attribute in ("src", "href", "action", "poster", "srcset"):
            if attribute in attrs:
                self.resources.append(attrs[attribute])


class PanelUITests(unittest.TestCase):
    def test_assets_are_local_and_tabs_have_sections(self):
        page = Page()
        page.feed((UI / "index.html").read_text())
        self.assertEqual(page.tabs, SCREENS)
        self.assertEqual(page.sections, SCREENS)
        self.assertTrue(page.resources)
        for resource in page.resources:
            self.assertTrue(resource.startswith("/") and not resource.startswith("//"), resource)
        self.assertIn("/manifest.webmanifest", page.resources)
        self.assertIn("/icon.svg", page.resources)
        prompt = page.dialogs["token-prompt"]
        self.assertIn("aria-labelledby", prompt)
        self.assertIn(prompt["aria-labelledby"], page.ids)
        self.assertIn("token-prompt-input", page.labels)
        css = (UI / "theme.css").read_text()
        self.assertNotRegex(css, r"(?i)@import|url\s*\(")
        manifest = json.loads((UI / "manifest.webmanifest").read_text())
        icons = {icon["sizes"]: icon for icon in manifest["icons"]}
        self.assertEqual(icons["192x192"]["src"], "/icon-192.png")
        self.assertEqual(icons["512x512"]["src"], "/icon-512.png")
        self.assertEqual(icons["any"]["src"], "/icon.svg")
        self.assertEqual((UI / "icon-192.png").read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual((UI / "icon-512.png").read_bytes()[:8], b"\x89PNG\r\n\x1a\n")

    @unittest.skipUnless(shutil.which("node"), "node is needed for the UI interaction test")
    def test_tabs_and_runtime_requests(self):
        script = r"""
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const screens = JSON.parse(process.argv[2]);
const requests = [];
class Node {
  constructor(tag = "") {
    this.tag = tag; this.children = []; this.attributes = {}; this.listeners = {};
    this.dataset = {}; this.hidden = false; this.checked = false; this.value = "";
  }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = nodes; }
  setAttribute(name, value) { this.attributes[name] = value; }
  removeAttribute(name) { delete this.attributes[name]; }
  addEventListener(name, callback) { this.listeners[name] = callback; }
  click() { return this.listeners.click(); }
  showModal() { this.open = true; }
  close() { this.open = false; }
  focus() { this.focused = true; }
  dispatchEvent() {}
}
const tabs = screens.map(name => { const n = new Node("button"); n.dataset.tab = name; return n; });
const sections = Object.fromEntries(screens.map(name => [name, new Node("section")]));
const contents = Object.fromEntries(screens.map(name => [name, new Node("div")]));
const controls = Object.fromEntries([
  "sample", "connection", "paired", "forget-token", "mark-read", "token-prompt",
  "token-prompt-form", "token-prompt-input", "token-prompt-error", "token-prompt-cancel",
  "command-form", "command", "command-status", "offline-status", "commands"
].map(name => [name, new Node()]));
let postError = null;
const document = {
  createElement: tag => new Node(tag),
  querySelector: selector => {
    const match = selector.match(/^#([\w-]+) \.content$/);
    return match ? contents[match[1]] : controls[selector.slice(1)];
  },
  querySelectorAll: () => tabs,
  getElementById: name => sections[name]
};
const fixture = {
  nodes: {nodes: [{node_id: "ok", health: "green", current_job: "child"}, {node_id: "unseen", health: "grey"}]},
  queue: {lanes: [{lane: "example", jobs: [
    {job_id: "job/example", privacy: "public", status: "running", target_repo: "example/project", control: {paused: false}},
    {job_id: "job-example", privacy: "public", status: "failed", target_repo: "example/project"},
    {job_id: "child", parent_id: "job/example", status: "done"}
  ]}]},
  approvals: {approvals: [{id: "example", kind: "example", status: "pending"}]},
  usage: {lanes: [{lane: "unknown", used: "unknown", left: "unknown"},
                  {lane: "low", used: 9, left: 1, warning: "80 percent", tokens_today: 4}]},
  logs: {logs: [{event: "failed_run", reference: "job-example", error: "execution_failed"},
    {event: "earlier", reference: "child", time: "2026-01-01T00:00:00Z"},
    {event: "latest", reference: "child", time: "2026-01-02T00:00:00Z"},
    {event: "redacted", reference: "child", time: "2026-01-03T00:00:00Z"},
    {event: "decision", lane: "example"}]},
  lanes: {lanes: [{name: "example", on: false, abilities: {}, limits: {}},
    {name: "destination", on: true, abilities: {}, limits: {}}]},
  stalled: {items: []},
  "morning-report": {since: "example", generated_at: "example", jobs_run: [],
    pull_requests_opened: null, scrape_results: null, failures: [], stalls: [], logs: []}
  ,flows: {flows: [{id: "flow-demo", name: "Daily report"}]}
};
function local(path) {
  assert.equal(typeof path, "string");
  assert(path.startsWith("/") && !path.startsWith("//"), `outside request: ${path}`);
  requests.push(path);
}
const storage = new Map();
const context = {
  document, localStorage: {
    getItem: key => storage.get(key) ?? null,
    setItem: (key, value) => storage.set(key, value),
    removeItem: key => storage.delete(key)
  },
  fetch: async (path, options) => {
    local(path);
    if (options && options.method === "POST") {
      requests.push(options);
      requests.push(JSON.parse(options.body));
      if (postError) return postError;
      return {ok: true, json: async () => ({})};
    }
    const name = path.split("/").pop().replace(".json", "").split("?")[0];
    return {ok: true, headers: {get: () => stale ? "1" : null}, json: async () => fixture[name]};
  },
  EventSource: class { constructor(path) { local(path); } addEventListener() {} },
  Event: class {},
  setInterval: () => {},
  window: {listeners: {}, addEventListener(name, callback) { this.listeners[name] = callback; }}
};
let queued = false;
let stale = false;
let replays = [];
context.panelOffline = {
  request: async (path, options) => queued ? {ok: true, queued: true} : context.fetch(path, options),
  replay: async token => { replays.push(token); }, discard: id => requests.push({discarded: id})
};
vm.runInNewContext(fs.readFileSync(process.argv[1], "utf8"), context);
setImmediate(async () => {
  const prompt = controls["token-prompt"];
  const promptInput = controls["token-prompt-input"];
  const promptError = controls["token-prompt-error"];
  assert.equal(prompt.open, true);
  let prevented = false;
  controls["token-prompt-form"].listeners.submit({preventDefault() { prevented = true; }});
  assert.equal(prevented, true);
  assert.equal(promptError.textContent, "Enter a token, or continue without one.");
  assert.equal(promptInput.attributes["aria-invalid"], "true");
  assert.equal(promptInput.focused, true);
  assert.equal(prompt.open, true);
  controls["token-prompt-cancel"].click();
  assert.equal(prompt.open, false);
  assert.equal(storage.has("panel-write-token"), false);
  assert.match(controls.connection.textContent, /read-only/);
  for (const [index, tab] of tabs.entries()) {
    tab.click();
    assert.equal(tab.attributes["aria-current"], "page");
    for (const [other, name] of screens.entries()) {
      assert.equal(sections[name].hidden, other !== index);
    }
  }
  assert.equal(contents.nodes.children[0].children[1].children[1].textContent, "unseen");
  assert.equal(contents.usage.children[0].children[0].textContent, "low");
  assert(contents.usage.children[0].children.some(child => child.tag === "progress"));
  assert(contents.usage.children[0].children.some(child => child.textContent === "Warning: low 80 percent."));
  assert(contents.usage.children[0].children[1].children.some(child => child.textContent === "tokens today"));
  assert(contents.usage.children[0].children[1].children.some(child => child.textContent === "4"));
  assert.equal(contents.usage.children[1].children[2].attributes["aria-label"], "unknown usage unknown");
  assert.equal(contents["morning-report"].children[0].children.length, 4);
  assert(contents.usage.children.some(child => child.textContent === "Measurements unknown — source unavailable or not provided."));
  assert(contents["morning-report"].children.some(child => child.textContent === "Measurements unknown — source unavailable or not provided."));
  fixture.usage.measurements = [{lane: "example", kind: "code", score: 0.75, reported_tokens: 42}];
  fixture.usage.ledger_available = true;
  fixture["morning-report"].lane_measurements = {available: true, measurements: [
    {lane: "example", kind: "code", outcome: "passed", duration_seconds: 12}
  ]};
  await context.refresh();
  const usageMeasurement = contents.usage.children.find(child => child.children.some(value => value.textContent === "Lane measurement"));
  const reportMeasurement = contents["morning-report"].children.find(child => child.children.some(value => value.textContent === "Lane measurement"));
  assert(usageMeasurement.children[1].children.some(value => value.textContent === "42"));
  assert(reportMeasurement.children[1].children.some(value => value.textContent === "12"));
  fixture["morning-report"].lane_measurements = {available: "unknown", measurements: null};
  await context.refresh();
  assert(contents["morning-report"].children.some(child => child.textContent === "Measurements unknown — source unavailable or not provided."));
  stale = true;
  await context.refresh();
  assert(controls.connection.textContent.includes("stale"));
  stale = false;
  const swarm = contents.swarm.children;
  const parentIndex = swarm.findIndex(child => child.tag === "article" &&
    child.children[1].children.some(value => value.textContent === "job/example"));
  assert(parentIndex >= 0);
  assert(swarm[parentIndex + 1].children[0].children[1].children.some(value => value.textContent === "child"));
  assert(swarm[parentIndex + 1].children[0].children[1].children.some(value => value.textContent === "ok"));
  const childEvent = swarm[parentIndex + 1].children[0].children.find(value =>
    value.children.some(nested => nested.textContent === "Last event"));
  assert(childEvent.children[1].children.some(value => value.textContent === "latest"));
  assert(!childEvent.children[1].children.some(value => value.textContent === "redacted"));
  const actions = contents.queue.children[2].children[2];
  assert.equal(actions.children[0].textContent, "Pause");
  await actions.children[0].click();
  assert.equal(controls.connection.textContent, "Enter the paired write token before controlling a job.");
  controls.paired.value = "example-paired-value";
  await controls.paired.listeners.change();
  assert.equal(replays.at(-1), controls.paired.value);
  await actions.children[0].click();
  assert(requests.includes("/v1/queue/job%2Fexample/control"));
  const post = requests.find(item => typeof item === "object");
  assert.equal(Boolean(post.headers["X-Panel-Token"] === controls.paired.value), true);
  assert.equal(JSON.parse(post.body).action, "pause");
  controls.paired.listeners.input();
  assert.equal(storage.get("panel-write-token"), controls.paired.value);
  controls.paired.value = "persisted-token";
  controls.paired.listeners.input();
  assert.equal(storage.get("panel-write-token"), "persisted-token");
  controls["forget-token"].click();
  assert.equal(controls.paired.value, "");
  assert.equal(storage.has("panel-write-token"), false);
  controls.paired.value = "paired-example";
  const refreshedActions = contents.queue.children[2].children[2];
  refreshedActions.children[1].value = "sample direction";
  refreshedActions.children[1].listeners.input();
  await context.refresh();
  assert.equal(contents.queue.children[2].children[2].children[1].value, "sample direction");
  const savedActions = contents.queue.children[2].children[2];
  await savedActions.children[2].click();
  assert(requests.some(item => typeof item === "object" && item.body &&
    JSON.parse(item.body).note === "sample direction"));
  fixture.queue.lanes[0].jobs[0].control.paused = true;
  await context.refresh();
  assert.equal(contents.queue.children[2].children[2].children[0].textContent, "Resume");
  assert.equal(contents.projects.children[0].children[0].textContent, "example/project");
  assert(contents.conductor.children.some(child => child.textContent === "Routing decisions"));
  controls.paired.value = "paired-example";
  const laneCard = contents.bots.children.find(child => child.children.some(
    nested => nested.textContent === "Request switch on"));
  await laneCard.children.find(child => child.textContent === "Request switch on").listeners.click();
  assert(requests.some(item => item.kind === "lane_switch" && item.target.on === true));
  const failedCard = contents["fix-it"].children.find(child => child.children.some(
    nested => nested.textContent === "Request re-queue"));
  await failedCard.children.find(child => child.textContent === "Request re-queue").listeners.click();
  assert(requests.some(item => item.kind === "requeue" && item.target.job_id === "job-example"));
  const takeover = swarm[parentIndex].children.find(child => child.textContent === "Request takeover");
  await takeover.click();
  assert(controls.connection.textContent.includes("Choose a destination"));
  swarm[parentIndex].children.find(child => child.tag === "select").value = "destination";
  await takeover.click();
  assert(requests.includes("/v1/queue/job%2Fexample/takeover"));
  assert(requests.some(item => item.lane === "destination" && !item.action && !item.kind));
  assert.equal(controls.connection.textContent, "Takeover approval requested — no handoff has run.");
  async function command(text) {
    controls.command.value = text;
    await controls["command-form"].listeners.submit({preventDefault() {}});
    return controls["command-status"].textContent;
  }
  assert((await command("/help")).includes("/takeover JOB"));
  assert.equal(await command("/status"), "Live data");
  assert.equal(await command("/report"), "Morning report opened.");
  assert.equal(sections["morning-report"].hidden, false);
  assert((await command("/run unknown")).includes("not found"));
  assert((await command("/run Daily report")).includes("Flow run requested"));
  assert(requests.includes("/v1/flows/flow-demo/run"));
  assert((await command("/nonsense")).includes("Unknown command"));
  assert((await command("/steer job/example")).includes("Unknown command"));
  const count = requests.length;
  assert((await command("/lane example maybe")).includes("invalid"));
  assert.equal(requests.length, count);
  await command("/pause job/example");
  await command("/resume job/example");
  await command("/steer job/example test direction");
  assert(requests.some(item => item.action === "steer" && item.note === "test direction"));
  await command("/approve example");
  await command("/deny example");
  assert(requests.some(item => item === "/v1/approvals/example"));
  assert(requests.some(item => item.action === "approve"));
  assert(requests.some(item => item.action === "decline"));
  await command("/requeue job-example");
  assert(requests.some(item => item.kind === "requeue" && item.target.job_id === "job-example"));
  await command("/lane example on");
  assert(requests.some(item => item.kind === "lane_switch" && item.target.lane === "example"));
  await command("/takeover job/example destination");
  assert.equal(requests.filter(item => item === "/v1/queue/job%2Fexample/takeover").length, 2);
  postError = {ok: false, status: 503, json: async () => ({error: "idempotency_unavailable"})};
  assert((await command("/takeover job/example destination")).includes("PANEL_CONTROLLER_STATE_DIR"));
  postError = null;
  queued = true;
  assert((await command("/requeue job-example")).includes("queued offline"));
  queued = false;
  context.window.listeners["panel-offline-queue"]({detail: [
    {id: "one", path: "/v1/approvals/one", conflict: 409},
    {id: "two", path: "/v1/approvals/two", conflict: 400}
  ]});
  assert.equal(controls["offline-status"].children.filter(child => child.tag === "button").length, 2);
  controls["offline-status"].children[2].click();
  assert(requests.some(item => item.discarded === "one"));
  await context.window.listeners.online();
  assert.equal(replays.at(-1), controls.paired.value);
  controls.sample.checked = true;
  await controls.sample.listeners.change();
  assert((await command("/takeover job/example destination")).includes("disabled"));
  const sampleActions = contents.queue.children[2].children[2];
  assert(sampleActions.children[0].disabled);
  assert(sampleActions.children[1].disabled);
  assert(sampleActions.children[2].disabled);
  assert(requests.includes("/v1/events"));
  for (const name of ["nodes", "queue", "approvals", "usage", "logs", "morning-report", "lanes", "stalled"]) {
    assert(requests.includes(`/v1/${name}`));
    assert(requests.includes(`/fixtures/${name}.json`));
  }
  controls.sample.checked = false;
  fixture.queue.lanes[0].jobs = [
    {job_id: "coordinator", status: "running", privacy: "public"},
    ...Array.from({length: 21}, (_, i) =>
      ({job_id: `helper-${i}`, parent_id: "coordinator", status: "done"})),
    {job_id: "hidden-descendant", parent_id: "helper-20", status: "done"}
  ];
  await context.refresh();
  const swarmBranches = contents.swarm.children.filter(child => child.className === "swarm-children");
  assert.equal(swarmBranches[0].children.filter(child => child.tag === "article").length, 20);
  assert(swarmBranches[0].children.some(child => child.textContent === "1 additional helper(s) not shown (limit 20 per coordinator)."));
  assert(!contents.swarm.children.some(child => child.tag === "article" &&
    child.children[1].children.some(value => value.textContent === "hidden-descendant")));
  storage.set("panel-write-token", "restored-token");
  prompt.open = false;
  vm.runInNewContext(fs.readFileSync(process.argv[1], "utf8"), {...context});
  assert.equal(controls.paired.value, "restored-token");
  assert.equal(prompt.open, false);

  storage.delete("panel-write-token");
  controls.paired.value = "";
  vm.runInNewContext(fs.readFileSync(process.argv[1], "utf8"), {...context});
  assert.equal(prompt.open, true);
  promptInput.value = "saved-from-prompt";
  controls["token-prompt-form"].listeners.submit({preventDefault() {}});
  assert.equal(controls.paired.value, "saved-from-prompt");
  assert.equal(storage.get("panel-write-token"), "saved-from-prompt");
  assert.equal(prompt.open, false);
  assert.equal(promptInput.value, "");
  controls["forget-token"].click();
  assert.equal(controls.paired.value, "");
  assert.equal(promptInput.value, "");
  assert.equal(storage.has("panel-write-token"), false);

  controls.paired.value = "";
  prompt.open = false;
  const blockedStorageContext = {
    ...context,
    localStorage: {
      getItem() { throw new Error("storage disabled"); },
      setItem() { throw new Error("storage disabled"); },
      removeItem() { throw new Error("storage disabled"); }
    }
  };
  vm.runInNewContext(fs.readFileSync(process.argv[1], "utf8"), blockedStorageContext);
  assert.equal(prompt.open, true);
  assert.match(controls.connection.textContent, /only be used for this visit/);
  promptInput.value = "session-only-token";
  controls["token-prompt-form"].listeners.submit({preventDefault() {}});
  assert.equal(controls.paired.value, "session-only-token");
  assert.equal(prompt.open, false);
  assert.match(controls.connection.textContent, /will not persist/);
});
"""
        result = subprocess.run(
            ["node", "-e", script, str(UI / "app.js"), json.dumps(SCREENS)],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
