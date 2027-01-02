import json
import shutil
import subprocess
import unittest
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import socket
import urllib.request
import time
from html.parser import HTMLParser
from pathlib import Path


UI = Path(__file__).resolve().parents[1] / "ui"
NAV_SCREENS = ["catch-up", "map", "problems", "work"]
MORE_SCREENS = ["logs", "health", "context"]
GROUPS = {
    "catch-up": ["morning-report", "approvals"],
    "map": ["nodes", "swarm", "flows", "conductor"],
    "problems": ["fix-it"],
    "work": ["queue", "slips", "projects", "bots", "usage"],
}
SECTIONS = ["nodes", "slips", "queue", "morning-report", "approvals", "usage", "logs",
            "swarm", "projects", "bots", "fix-it", "conductor", "health", "context", "flows"]


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tabs = []
        self.more_tabs = []
        self.views = {}
        self.more_button = False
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
        if tag == "button" and "data-more-tab" in attrs:
            self.more_tabs.append(attrs["data-more-tab"])
        if tag == "button" and "data-view" in attrs:
            self.views[attrs["data-view"]] = attrs["data-group"]
        if attrs.get("id") == "more-button":
            self.more_button = True
        if tag == "section":
            self.sections.append(attrs.get("id"))
        for attribute in ("src", "href", "action", "poster", "srcset"):
            if attribute in attrs:
                self.resources.append(attrs[attribute])


class PanelUITests(unittest.TestCase):
    def test_assets_are_local_and_tabs_have_sections(self):
        page = Page()
        page.feed((UI / "index.html").read_text())
        self.assertEqual(page.tabs, NAV_SCREENS)
        self.assertEqual(page.more_tabs, MORE_SCREENS)
        self.assertTrue(page.more_button)
        self.assertEqual(page.sections, SECTIONS)
        self.assertEqual(page.views, {view: group for group, views in GROUPS.items() if group != "catch-up" for view in views})
        self.assertEqual(set(page.sections), set(page.views) | set(page.more_tabs) | set(GROUPS["catch-up"]))
        self.assertIn("stall-status", page.ids)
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

    def test_four_bottom_tabs_fit_at_360px(self):
        page = Page()
        page.feed((UI / "index.html").read_text())
        css = (UI / "theme.css").read_text()

        self.assertEqual(len(page.tabs), 4)
        self.assertEqual(set(page.more_tabs), set(MORE_SCREENS))
        self.assertNotIn("overflow-x: auto", css)
        self.assertIn("overflow: hidden", css)
        self.assertIn("flex: 1 1 0", css)
        self.assertIn("min-width: 0", css)
        self.assertIn("min-height: 48px", css)

    @unittest.skipUnless(
        shutil.which("chromium") or shutil.which("chromium-browser") or shutil.which("google-chrome"),
        "A Chromium browser is needed for the rendered 360px layout test",
    )
    def test_rendered_360px_bottom_tabs_have_no_sideways_scroll(self):
        if not shutil.which("node"):
            self.skipTest("Node is needed for the Chromium DevTools test")
        websocket_support = subprocess.run(
            ["node", "-e", "process.exit(typeof WebSocket === 'function' ? 0 : 1)"],
            capture_output=True,
        )
        if websocket_support.returncode != 0:
            self.skipTest("A Node with global WebSocket support is needed")

        class QuietHandler(SimpleHTTPRequestHandler):
            def log_message(self, *_args):
                return

        handler = lambda *args, **kwargs: QuietHandler(
            *args, directory=str(UI), **kwargs
        )
        server = ThreadingHTTPServer(("localhost", 0), handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        port = server.server_address[1]

        with socket.socket() as sock:
            sock.bind(("localhost", 0))
            debug_port = sock.getsockname()[1]

        browser = shutil.which("chromium") or shutil.which("chromium-browser") or shutil.which("google-chrome")
        chrome = subprocess.Popen([
            browser, "--headless", "--disable-gpu", "--no-sandbox",
            "--remote-debugging-port={}".format(debug_port),
            "--window-size=360,800", "about:blank",
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            endpoint = None
            for _ in range(40):
                try:
                    with urllib.request.urlopen(
                        "http://localhost:{}/json".format(debug_port), timeout=0.25
                    ) as response:
                        pages = json.loads(response.read())
                    if pages:
                        endpoint = pages[0]["webSocketDebuggerUrl"]
                        break
                except Exception:
                    time.sleep(0.05)
            self.assertIsNotNone(endpoint)

            script = r"""
const assert = require("node:assert/strict");
const ws = new WebSocket(process.argv[2]);
let id = 0;
const pending = new Map();
ws.addEventListener("message", event => {
  const message = JSON.parse(event.data);
  if (message.id && pending.has(message.id)) {
    const {resolve, reject} = pending.get(message.id);
    pending.delete(message.id);
    if (message.error) reject(new Error(message.error.message)); else resolve(message.result);
  }
});
const send = (method, params = {}) => new Promise((resolve, reject) => {
  const call = ++id;
  pending.set(call, {resolve, reject});
  ws.send(JSON.stringify({id: call, method, params}));
});
ws.addEventListener("open", async () => {
  try {
    await send("Page.enable");
    await send("Runtime.enable");
    await send("Emulation.setDeviceMetricsOverride", {
      width: 360, height: 800, deviceScaleFactor: 1, mobile: true
    });
    await send("Page.navigate", {url: process.argv[3]});
    await new Promise(resolve => setTimeout(resolve, 600));
    const result = await send("Runtime.evaluate", {
      expression: `JSON.stringify({
        innerWidth: window.innerWidth,
        bodyScrollWidth: document.body.scrollWidth,
        documentScrollWidth: document.documentElement.scrollWidth,
        nav: (() => {
          const el = document.querySelector("nav");
          const r = el.getBoundingClientRect();
          return {left:r.left, right:r.right, width:r.width, scrollWidth:el.scrollWidth, clientWidth:el.clientWidth};
        })(),
        tabs: [...document.querySelectorAll("nav button")].map(el => {
          const r = el.getBoundingClientRect();
          return {left:r.left, right:r.right, width:r.width, height:r.height};
        }),
        moreAccess: (() => {
          const moreButton = document.querySelector("#more-button");
          moreButton.click();
          const menu = document.querySelector("#more-menu");
          const names = [...menu.querySelectorAll("[data-more-tab]")].map(el => el.dataset.moreTab);
          const access = {};
          for (const name of names) {
            [...menu.querySelectorAll("[data-more-tab]")]
              .find(el => el.dataset.moreTab === name).click();
            moreButton.click();
            access[name] = document.querySelector("#" + name).hidden === false;
          }
          moreButton.click();
          return access;
        })(),
        more: document.querySelector("#more-button").getBoundingClientRect().toJSON()
      })`,
      returnByValue: true
    });
    process.stdout.write(result.result.value);
  } catch (error) {
    console.error(error.stack || error);
    process.exitCode = 1;
  } finally {
    ws.close();
  }
});
"""
            url = "http://localhost:{}/index.html".format(port)
            result = subprocess.run(
                ["node", "-e", script, "unused", endpoint, url],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            dimensions = json.loads(result.stdout)
            self.assertEqual(dimensions["innerWidth"], 360)
            self.assertLessEqual(dimensions["bodyScrollWidth"], 360)
            self.assertLessEqual(dimensions["documentScrollWidth"], 360)
            self.assertEqual(len(dimensions["tabs"]), 4)
            self.assertLessEqual(dimensions["nav"]["scrollWidth"], dimensions["nav"]["clientWidth"])
            for tab in dimensions["tabs"]:
                self.assertGreaterEqual(tab["width"], 48)
                self.assertGreaterEqual(tab["height"], 48)
                self.assertGreaterEqual(tab["left"], 0)
                self.assertLessEqual(tab["right"], 360)
            self.assertGreaterEqual(dimensions["more"]["height"], 48)
            self.assertEqual(dimensions["moreAccess"], {
                name: True for name in MORE_SCREENS
            })
        finally:
            chrome.terminate()
            chrome.wait(timeout=5)
            server.shutdown()
            server.server_close()

    @unittest.skipUnless(shutil.which("node"), "node is needed for the UI interaction test")
    def test_tabs_and_runtime_requests(self):
        script = r"""
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const navScreens = JSON.parse(process.argv[2]);
const screens = JSON.parse(process.argv[3]);
const groups = JSON.parse(process.argv[4]);
const moreScreens = JSON.parse(process.argv[5]);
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
const tabs = navScreens.map(name => { const n = new Node("button"); n.dataset.tab = name; return n; });
const views = Object.entries(groups).filter(([group]) => group !== "catch-up").flatMap(([group, names]) => names.map(name => {
  const n = new Node("button"); n.dataset.view = name; n.dataset.group = group; return n;
}));
const menuTabs = moreScreens.map(name => { const n = new Node("button"); n.dataset.moreTab = name; return n; });
const sections = Object.fromEntries(screens.map(name => [name, new Node("section")]));
const contents = Object.fromEntries(screens.map(name => [name, new Node("div")]));
const controls = Object.fromEntries([
  "sample", "connection", "paired", "forget-token", "mark-read", "token-prompt",
  "token-prompt-form", "token-prompt-input", "token-prompt-error", "token-prompt-cancel",
  "command-form", "command", "command-status", "offline-status", "commands",
  "stall-status", "stall-open", "group-views", "more-button", "more-menu", "report-window"
].map(name => [name, new Node()]));
let postError = null;
const document = {
  createElement: tag => new Node(tag),
  querySelector: selector => {
    const match = selector.match(/^#([\w-]+) \.content$/);
    return match ? contents[match[1]] : controls[selector.slice(1)];
  },
  querySelectorAll: selector => selector === "nav button" ? tabs :
    selector === "[data-view]" ? views : selector === "[data-more-tab]" ? menuTabs : [],
  getElementById: name => sections[name]
};
const fixture = {
  nodes: {nodes: [{node_id: "ok", health: "green", current_job: "child"}, {node_id: "unseen", health: "grey"}]},
  queue: {lanes: [{lane: "example", jobs: [
    {job_id: "job/example", privacy: "public", status: "running", target_repo: "example/project", control: {paused: false}},
    {job_id: "job-example", privacy: "public", status: "failed", target_repo: "example/project"},
    {job_id: "child", parent_id: "job/example", status: "done"}
  ]}]},
  approvals: {approvals: [
    {id: "example", kind: "example", status: "pending",
      requested_by: "Panel API", approval_effect: "Enable the selected lane.",
      approval_source: "panel_action"},
    {id: "completed-example", kind: "outbound_send", status: "approved"},
    {id: "controller-example", kind: "code", status: "pending",
      requested_by: "Flow flow-example", approval_effect: "Run the approved flow task.",
      approval_source: "controller"}
  ]},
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
const eventHandlers = {};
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
    const name = path.split("?")[0].split("/").pop().replace(".json", "");
    return {ok: true, headers: {get: () => stale ? "1" : null}, json: async () => fixture[name]};
  },
  EventSource: class { constructor(path) { local(path); } addEventListener(name, callback) { eventHandlers[name] = callback; } },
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
  for (const tab of tabs) {
    tab.click();
    assert.equal(tab.attributes["aria-current"], "page");
    assert.equal(sections[groups[tab.dataset.tab][0]].hidden, false);
    for (const view of views) {
      assert.equal(view.hidden, view.dataset.group !== tab.dataset.tab);
      if (!view.hidden) {
        view.click();
        for (const name of screens) assert.equal(sections[name].hidden, name !== view.dataset.view);
        assert.equal(tab.attributes["aria-current"], "page");
      }
    }
  }
  for (const item of menuTabs) {
    item.click();
    assert.equal(sections[item.dataset.moreTab].hidden, false);
    assert(tabs.every(tab => !tab.attributes["aria-current"]));
  }
  fixture.stalled.items = [{type:"lane", id:"example", last_progress:"2026-01-01T00:00:00Z"}];
  await eventHandlers.flow_stalled();
  assert.match(controls["stall-status"].textContent, /1 stall/);
  controls["stall-open"].click();
  assert.equal(sections["fix-it"].hidden, false);
  fixture.stalled.items = [];
  await eventHandlers.health_changed();
  assert.equal(controls["stall-open"].hidden, true);
  tabs[0].click();
  assert.equal(sections.approvals.hidden, false);
  assert.equal(sections["morning-report"].hidden, false);
  assert.equal(controls["group-views"].hidden, true);
  assert.equal(contents.approvals.children.length, 2, "only pending approvals shown");
  const recent = requests.filter(path => typeof path === "string" && path.startsWith("/v1/morning-report?since=")).at(-1);
  assert(recent, "default catch-up requests an explicit since window");
  const recentSince = new Date(decodeURIComponent(recent.split("=")[1])).getTime();
  assert(Math.abs(Date.now() - recentSince - 8*3600000) < 10000);
  controls["report-window"].value = "48h";
  await controls["report-window"].listeners.change();
  const longer = requests.filter(path => typeof path === "string" && path.startsWith("/v1/morning-report?since=")).at(-1);
  assert(Math.abs(Date.now() - new Date(decodeURIComponent(longer.split("=")[1])).getTime() - 48*3600000) < 10000);
  assert(contents["morning-report"].children.some(child => child.textContent === "Automatic recovery is not recorded by this API."));
  assert(!JSON.stringify(contents["morning-report"].children).includes("Routing logs (last 1000 records)"));
  fixture["morning-report"].generated_at = new Date(Date.now()-1000).toISOString();
  await context.refresh();
  await controls["mark-read"].listeners.click();
  assert.equal(controls["report-window"].value, "read");
  assert.equal(storage.get("panel-report-checkpoint"), fixture["morning-report"].generated_at);
  assert(requests.some(path => path === "/v1/morning-report?since=" + encodeURIComponent(fixture["morning-report"].generated_at)));
  assert.equal(contents.nodes.children[0].children[1].children[1].textContent, "unseen");
  assert.equal(contents.usage.children[0].children[0].textContent, "low");
  assert(contents.usage.children[0].children.some(child => child.tag === "progress"));
  assert(contents.usage.children[0].children.some(child => child.textContent === "Warning: low 80 percent."));
  assert(contents.usage.children[0].children[1].children.some(child => child.textContent === "tokens today"));
  assert(contents.usage.children[0].children[1].children.some(child => child.textContent === "4"));
  assert.equal(contents.usage.children[1].children[2].attributes["aria-label"], "unknown usage unknown");
  assert(contents.approvals.children[0].children[1].children.some(
    child => child.textContent === "Panel API"));
  assert(contents.approvals.children[0].children[1].children.some(
    child => child.textContent === "Enable the selected lane."));
  assert(contents.approvals.children[1].children.some(
    child => child.textContent === "This controller approval requires its configured owner verifier."));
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
  const parent = swarm.find(child => child.tag === "details" &&
    child.children[0].textContent.includes("job/example"));
  assert(parent);
  assert.equal(parent.open, false);
  assert.equal(parent.children[0].tag, "summary");
  const parentCard = parent.children[1];
  const child = parent.children[2].children[0];
  assert(child.children[0].textContent.includes("child"));
  assert(child.children[1].children[1].children.some(value => value.textContent === "ok"));
  const childEvent = child.children[1].children.find(value =>
    value.children.some(nested => nested.textContent === "Last event"));
  assert(childEvent.children[1].children.some(value => value.textContent === "latest"));
  assert(!childEvent.children[1].children.some(value => value.textContent === "redacted"));
  const descendants = node => [node, ...node.children.flatMap(descendants)];
  const findActions = () => descendants(contents.queue).find(node =>
    node.className === "actions" && node.children.some(child => child.tag === "textarea"));
  const workGroups = descendants(contents.queue).filter(node => node.className === "card work-group");
  assert(workGroups.length, "grouped Work cards");
  assert(workGroups.every(group => descendants(group).filter(node => node.tag === "progress").length === 1));
  assert(descendants(contents.queue).some(node => node.textContent === "Finish: unknown"));
  assert(descendants(contents.queue).some(node => node.textContent === "Auto-run: unknown"));
  const actions = findActions();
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
  const refreshedActions = findActions();
  refreshedActions.children[1].value = "sample direction";
  refreshedActions.children[1].listeners.input();
  await context.refresh();
  assert.equal(findActions().children[1].value, "sample direction");
  const savedActions = findActions();
  await savedActions.children[2].click();
  assert(requests.some(item => typeof item === "object" && item.body &&
    JSON.parse(item.body).note === "sample direction"));
  fixture.queue.lanes[0].jobs[0].control.paused = true;
  await context.refresh();
  assert.equal(findActions().children[0].textContent, "Resume");
  assert(descendants(contents.projects).some(node => node.textContent === "example/project"));
  assert(contents.conductor.children.some(child => child.textContent === "Routing decisions"));
  controls.paired.value = "paired-example";
  fixture.decisions = {decisions: [{decision_id: "11111111-1111-4111-8111-111111111111",
    privacy: "public", lane: "example", runner_up: "destination", reason_code: "selected",
    reference: "job-example", time: "2026-01-01T00:00:00Z"},
    {decision_id: "22222222-2222-4222-8222-222222222222",
     privacy: "public", lane: "example", runner_up: "destination", reason_code: "selected",
     reference: "job-example", time: "2026-01-01T00:01:00Z"},
    {decision_id: "33333333-3333-4333-8333-333333333333",
     privacy: "kid", lane: "example", runner_up: "destination", reason_code: "private",
     reference: "do-not-render"}]};
  await context.refresh();
  const feedback = descendants(contents.bots).find(node => node.textContent === "Agree");
  const disagree = descendants(contents.bots).find(node => node.textContent === "Disagree");
  assert(feedback && disagree);
  assert(!feedback.disabled);
  const testFeedbackPath = "/v1/decisions/11111111-1111-4111-8111-111111111111/feedback";
  await feedback.click();
  assert(requests.includes(testFeedbackPath));
  assert(requests.some(item => item && item.verdict === "agree"));
  assert(requests.some(item => item && item.headers && item.method === "POST" &&
    item.headers["X-Panel-Token"] === controls.paired.value &&
    JSON.parse(item.body).verdict === "agree"));
  // Another real public record may be disagreed with, with fresh server approval.
  await context.refresh();
  const disagreeButtons = descendants(contents.bots).filter(node => node.textContent === "Disagree");
  assert.equal(disagreeButtons.length, 2);
  assert(disagreeButtons[0].disabled);
  assert(!disagreeButtons[1].disabled);
  await disagreeButtons[1].click();
  assert(requests.includes("/v1/decisions/22222222-2222-4222-8222-222222222222/feedback"));
  assert(requests.some(item => item && item.verdict === "disagree"));
  assert(!JSON.stringify(contents.bots).includes("do-not-render"));
  const laneCard = contents.bots.children.find(child => child.children.some(
    nested => nested.textContent === "Request switch on"));
  await laneCard.children.find(child => child.textContent === "Request switch on").listeners.click();
  assert(requests.some(item => item.kind === "lane_switch" && item.target.on === true));
  const failedCard = contents["fix-it"].children.find(child => child.children.some(
    nested => nested.textContent === "Request re-queue"));
  await failedCard.children.find(child => child.textContent === "Request re-queue").listeners.click();
  assert(requests.some(item => item.kind === "requeue" && item.target.job_id === "job-example"));
  const takeover = parentCard.children.find(child => child.textContent === "Request takeover");
  await takeover.click();
  assert(controls.connection.textContent.includes("Choose a destination"));
  parentCard.children.find(child => child.tag === "select").value = "destination";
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
  const sampleActions = findActions();
  assert(sampleActions.children[0].disabled);
  assert(sampleActions.children[1].disabled);
  assert(sampleActions.children[2].disabled);
  assert(descendants(contents.bots).filter(node => ["Agree", "Disagree"].includes(node.textContent))
    .every(button => button.disabled));
  assert(requests.includes("/v1/events"));
  for (const name of ["nodes", "queue", "approvals", "usage", "logs", "morning-report", "lanes", "stalled"]) {
    assert(requests.some(path => path === `/v1/${name}` || (typeof path === "string" && path.startsWith(`/v1/${name}?`))));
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
  const swarmBranches = contents.swarm.children.flatMap(child => child.children.filter(nested => nested.className === "swarm-children"));
  assert.equal(swarmBranches[0].children.filter(child => child.tag === "details").length, 20);
  assert(swarmBranches[0].children.some(child => child.textContent === "1 additional helper(s) not shown (limit 20 per coordinator)."));
  assert(!JSON.stringify(contents.swarm.children).includes("hidden-descendant"));
  fixture.queue.lanes[0].jobs = [
    {job_id: "r1", kind: "scrape", status: "done", batch_id: "research-1", auto_run: true,
      finish_at: "2027-01-03T00:00:00Z", privacy: "public"},
    {job_id: "r2", kind: "scrape", status: "running", batch_id: "research-1", auto_run: true,
      finish_at: "2027-01-03T00:00:00Z", privacy: "public"},
    {job_id: "b1", kind: "code", status: "queued"},
    {job_id: "l1", kind: "code", status: "queued", target_repo: "example/uclrcde"},
    {job_id: "t1", work_category: "training", status: "queued"},
    {job_id: "unknown", status: "queued"}
  ];
  await context.refresh();
  const categories = descendants(contents.queue);
  for (const category of ["Research", "Building", "Legal engine", "Training", "Uncategorised"]) {
    assert(categories.some(node => node.textContent === category), category);
  }
  const batch = categories.find(node => node.className === "card work-group" &&
    node.children[0].textContent === "research-1");
  assert(batch);
  const bar = descendants(batch).find(node => node.tag === "progress");
  assert.equal(bar.value, 1);
  assert.equal(bar.max, 2);
  assert(descendants(batch).some(node => node.textContent === "Auto-run: on"));
  assert(descendants(batch).some(node => node.textContent === "Finish: 2027-01-03T00:00:00Z"));
  // Render the checked-in API fixtures in sample mode; no live request or write.
  const path = require("node:path");
  for (const name of ["nodes","queue","approvals","usage","logs","morning-report","lanes","stalled","decisions"]) {
    fixture[name] = JSON.parse(fs.readFileSync(path.join(path.dirname(process.argv[1]), "..", "api", "fixtures", name+".json"), "utf8"));
  }
  controls.sample.checked = true;
  await controls.sample.listeners.change();
  for (const view of screens.filter(name => name !== "flows" && name !== "slips")) {
    assert(contents[view].children.length, `empty fixture view: ${view}`);
  }
  controls.sample.checked = false;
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
            ["node", "-e", script, str(UI / "app.js"),
             json.dumps(NAV_SCREENS), json.dumps(SECTIONS), json.dumps(GROUPS), json.dumps(MORE_SCREENS)],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
