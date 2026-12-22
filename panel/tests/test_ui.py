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
NAV_SCREENS = ["nodes", "queue", "approvals", "usage", "logs", "morning-report"]
MORE_SCREENS = ["projects", "bots", "fix-it", "conductor", "health", "context", "flows"]
SECTIONS = NAV_SCREENS + MORE_SCREENS


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tabs = []
        self.more_tabs = []
        self.more_button = False
        self.sections = []
        self.resources = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "button" and "data-tab" in attrs:
            self.tabs.append(attrs["data-tab"])
        if tag == "button" and "data-more-tab" in attrs:
            self.more_tabs.append(attrs["data-more-tab"])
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
        self.assertTrue(page.resources)
        for resource in page.resources:
            self.assertTrue(resource.startswith("/") and not resource.startswith("//"), resource)
        css = (UI / "theme.css").read_text()
        self.assertNotRegex(css, r"(?i)@import|url\s*\(")

    def test_six_bottom_tabs_fit_at_360px(self):
        page = Page()
        page.feed((UI / "index.html").read_text())
        css = (UI / "theme.css").read_text()

        self.assertEqual(len(page.tabs), 6)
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
            self.assertEqual(len(dimensions["tabs"]), 6)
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
}
const tabs = navScreens.map(name => { const n = new Node("button"); n.dataset.tab = name; return n; });
const sections = Object.fromEntries(screens.map(name => [name, new Node("section")]));
const contents = Object.fromEntries(screens.map(name => [name, new Node("div")]));
const controls = Object.fromEntries(["sample", "connection", "paired", "mark-read"].map(name => [name, new Node()]));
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
  approvals: {approvals: [
    {id: "example", kind: "example", status: "pending",
      requested_by: "Panel API", approval_effect: "Enable the selected lane.",
      approval_source: "panel_action"},
    {id: "controller-example", kind: "code", status: "pending",
      requested_by: "Flow flow-example", approval_effect: "Run the approved flow task.",
      approval_source: "controller"}
  ]},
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
const context = {
  document, localStorage: {getItem: () => null, setItem: () => {}},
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
  setInterval: () => {}
};
vm.runInNewContext(fs.readFileSync(process.argv[1], "utf8"), context);
setImmediate(async () => {
  for (const [index, tab] of tabs.entries()) {
    tab.click();
    assert.equal(tab.attributes["aria-current"], "page");
    for (const [other, name] of navScreens.entries()) {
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
  assert(contents.approvals.children[0].children[1].children.some(
    child => child.textContent === "Panel API"));
  assert(contents.approvals.children[0].children[1].children.some(
    child => child.textContent === "Enable the selected lane."));
  assert(contents.approvals.children[1].children.some(
    child => child.textContent === "This controller approval requires its configured owner verifier."));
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
});
"""
        result = subprocess.run(
            ["node", "-e", script, str(UI / "app.js"),
             json.dumps(NAV_SCREENS), json.dumps(SECTIONS)],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
