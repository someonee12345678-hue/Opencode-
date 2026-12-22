import json
import shutil
import subprocess
import unittest
from html.parser import HTMLParser
from pathlib import Path


UI = Path(__file__).resolve().parents[1] / "ui"
SCREENS = ["nodes", "queue", "approvals", "usage", "logs", "morning-report",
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
  "token-prompt-form", "token-prompt-input", "token-prompt-error", "token-prompt-cancel"
].map(name => [name, new Node()]));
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
  nodes: {nodes: [{node_id: "ok", health: "green"}, {node_id: "unseen", health: "grey"}]},
  queue: {lanes: [{lane: "example", jobs: [
    {job_id: "job/example", status: "running", target_repo: "example/project", control: {paused: false}},
    {job_id: "job-example", privacy: "public", status: "failed", target_repo: "example/project"}
  ]}]},
  approvals: {approvals: [{id: "example", kind: "example", status: "pending"}]},
  usage: {lanes: [{lane: "unknown", used: "unknown", left: "unknown"},
                  {lane: "low", used: 9, left: 1, warning: "80 percent", tokens_today: 4}]},
  logs: {logs: [{event: "failed_run", reference: "job-example", error: "execution_failed"},
    {event: "decision", lane: "example"}]},
  lanes: {lanes: [{name: "example", on: false, abilities: {}, limits: {}}]},
  stalled: {items: []},
  "morning-report": {since: "example", generated_at: "example", jobs_run: [],
    pull_requests_opened: null, scrape_results: null, failures: [], stalls: [], logs: []}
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
      return {ok: true, json: async () => ({})};
    }
    const name = path.split("/").pop().replace(".json", "").split("?")[0];
    return {ok: true, json: async () => fixture[name]};
  },
  EventSource: class { constructor(path) { local(path); } addEventListener() {} },
  Event: class {},
  setInterval: () => {}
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
  const actions = contents.queue.children[2].children[2];
  assert.equal(actions.children[0].textContent, "Pause");
  await actions.children[0].click();
  assert.equal(controls.connection.textContent, "Enter the paired write token before controlling a job.");
  controls.paired.value = "example-paired-value";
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
  controls.sample.checked = true;
  await controls.sample.listeners.change();
  const sampleActions = contents.queue.children[2].children[2];
  assert(sampleActions.children[0].disabled);
  assert(sampleActions.children[1].disabled);
  assert(sampleActions.children[2].disabled);
  assert(requests.includes("/v1/events"));
  for (const name of ["nodes", "queue", "approvals", "usage", "logs", "morning-report", "lanes", "stalled"]) {
    assert(requests.includes(`/v1/${name}`));
    assert(requests.includes(`/fixtures/${name}.json`));
  }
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
