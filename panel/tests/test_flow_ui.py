import json
import shutil
import subprocess
import unittest
from html.parser import HTMLParser
from pathlib import Path


UI = Path(__file__).resolve().parents[1] / "ui"


class FlowPage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.flow_tab = None
        self.flow_section = False
        self.assets = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "button" and attrs.get("data-tab") == "flows":
            self.flow_tab = attrs
        if tag == "section" and attrs.get("id") == "flows":
            self.flow_section = True
        for attr in ("src", "href", "action", "poster", "srcset"):
            if attr in attrs:
                self.assets.append(attrs[attr])


class FlowUITests(unittest.TestCase):
    def test_flows_tab_has_local_canvas_and_import_controls(self):
        page = FlowPage()
        page.feed((UI / "index.html").read_text())
        self.assertIsNotNone(page.flow_tab)
        self.assertTrue(page.flow_section)
        self.assertTrue((UI / "app.js").is_file())
        self.assertTrue((UI / "theme.css").is_file())
        self.assertIn('id="flow-canvas"', (UI / "index.html").read_text())
        self.assertIn('id="flow-import-file"', (UI / "index.html").read_text())
        self.assertIn('id="flow-sheet"', (UI / "index.html").read_text())
        self.assertNotRegex((UI / "theme.css").read_text(), r"(?i)@import|url\s*\(")
        for asset in page.assets:
            self.assertTrue(asset.startswith("/") and not asset.startswith("//"), asset)

    @unittest.skipUnless(shutil.which("node"), "node is needed for the Flow UI interaction test")
    def test_canvas_connect_drag_undo_and_validation(self):
        script = r"""
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const screens = ["nodes", "queue", "swarm", "approvals", "usage", "logs", "morning-report",
  "projects", "bots", "fix-it", "conductor", "health", "context", "flows"];
const sources = [...screens, "lanes", "stalled"];
class Node {
  constructor(tag = "") {
    this.tag = tag; this.children = []; this.attributes = {}; this.listeners = {};
    this.dataset = {}; this.hidden = false; this.checked = false; this.value = "";
    this.disabled = false; this.files = []; this.parentNode = null;
  }
  append(...items) { for (const item of items) { item.parentNode = this; this.children.push(item); } }
  replaceChildren(...items) { this.children = []; this.append(...items); }
  setAttribute(name, value) { this.attributes[name] = String(value); }
  removeAttribute(name) { delete this.attributes[name]; }
  addEventListener(name, callback) { (this.listeners[name] ||= []).push(callback); }
  dispatch(name, event = {}) {
    let result;
    for (const callback of this.listeners[name] || []) result = callback({target: this, ...event});
    return result;
  }
  click() { return this.dispatch("click"); }
  closest(selector) {
    for (let node = this; node; node = node.parentNode) {
      const classes = String(node.attributes.class || node.className || "").split(/\s+/);
      if (selector === ".flow-canvas-node" && classes.includes("flow-canvas-node")) return node;
      if (selector === ".flow-port:not(.flow-input)" &&
          classes.includes("flow-port") && !classes.includes("flow-input")) return node;
    }
    return null;
  }
  getBoundingClientRect() { return {left: 0, top: 0, width: 700, height: 440}; }
  setPointerCapture() {}
  showModal() { this.open = true; }
  close() { this.open = false; }
  focus() { this.focused = true; }
}
const tabs = screens.map(name => { const n = new Node("button"); n.dataset.tab = name; return n; });
const sections = Object.fromEntries(screens.map(name => [name, new Node("section")]));
const contents = Object.fromEntries(sources.map(name => [name, new Node("div")]));
const controls = Object.fromEntries([
  "sample", "connection", "paired", "forget-token", "mark-read", "token-prompt",
  "token-prompt-form", "token-prompt-input", "token-prompt-error", "token-prompt-cancel",
  "command-form", "command", "command-status", "offline-status", "flow-nodes", "flow-canvas", "flows-tab",
  "flow-refresh", "flow-search", "flow-starter", "flow-list", "flow-editor", "flow-save",
  "flow-run", "flow-export", "flow-delete", "flow-undo", "flow-redo", "flow-import",
  "flow-add-kind", "flow-add-node", "flow-remove-edge", "flow-zoom-in", "flow-zoom-out",
  "flow-reset-view", "flow-sheet-close", "flow-sheet", "flow-sheet-content", "flow-sheet-title",
  "flow-name", "flow-validation", "flow-interaction", "flow-connections", "flow-source",
  "flow-output", "flow-target", "flow-import-file", "flow-runs", "flow-status", "flow-download"
].map(name => [name, new Node(name === "flow-canvas" ? "svg" : "div")]));
controls["flow-sheet"].hidden = true;
const validFlow = {
  id: "sample-flow", name: "safe", version: "flow/1",
  nodes: [
    {id: "start", kind: "trigger_manual", config: {}, position: {x: 0, y: 0}},
    {id: "out", kind: "output", config: {kind: "chat"}, position: {x: 1, y: 0}}
  ],
  connections: [{source: "start", target: "out", output: "triggered"}]
};
const apiRequests = [];
let holdRun = false;
let resolveRun;
let importStatus = 201;
let importedFlow = JSON.parse(JSON.stringify(validFlow));
importedFlow.id = "imported-flow";
importedFlow.name = "Imported flow";
const document = {
  createElement: tag => new Node(tag),
  createElementNS: (_namespace, tag) => new Node(tag),
  querySelector: selector => {
    const match = selector.match(/^#([\w-]+) \.content$/);
    if (selector === "#flows") return sections.flows;
    return match ? contents[match[1]] : controls[selector.slice(1)];
  },
  querySelectorAll: selector => selector === "nav button" ? tabs : [],
  getElementById: name => sections[name]
};
const context = {
  document,
  window: {addEventListener() {}},
  localStorage: {getItem: () => null, setItem: () => {}},
  fetch: async (path, options = {}) => {
    if (path.startsWith("/v1/flows") || path === "/v1/lanes") apiRequests.push({path, options});
    if (path === "/v1/flows" && options.method === "POST") {
      const flow = JSON.parse(options.body);
      return {ok: true, json: async () => ({flow})};
    }
    if (path === "/v1/flows") {
      return {ok: true, json: async () => ({flows: [{id: "sample-flow", name: "safe", version: "flow/1"}]})};
    }
    if (path === "/v1/lanes") {
      return {ok: true, json: async () => ({lanes: [{name: "safe-lane", on: true, abilities: {}, limits: {}}]})};
    }
    if (path === "/v1/flows/import-n8n") {
      if (importStatus === 422) {
        return {ok: false, status: 422, json: async () => ({draft: importedFlow, saved: false,
          unmapped: [{id: "safe-node-3", type: "n8n-nodes-base.unsupported"}]})};
      }
      return {ok: true, json: async () => ({flow: importedFlow, unmapped: [
        {id: "node-3", type: "n8n-nodes-base.unsupported"}
      ], saved: true})};
    }
    if (path.endsWith("/run")) {
      if (holdRun) return new Promise(resolve => { resolveRun = resolve; });
      return {ok: false, status: 503, json: async () => ({})};
    }
    if (path.endsWith("/runs")) return {ok: true, json: async () => ({runs: []})};
    if (path.startsWith("/v1/flows/")) return {ok: true, json: async () => ({flow: validFlow})};
    return {ok: false, status: 404, json: async () => ({})};
  },
  EventSource: class { addEventListener() {} },
  setInterval: () => {},
  setTimeout,
  clearTimeout,
  Math,
  URL,
  console
};
vm.runInNewContext(fs.readFileSync(process.argv[1], "utf8"), context);
setImmediate(async () => {
  controls["flow-starter"].click();
  const svg = controls["flow-canvas"];
  const groups = () => svg.children.filter(node =>
    String(node.attributes.class || "").includes("flow-canvas-node"));
  const edges = () => svg.children.filter(node =>
    String(node.attributes.class || "").includes("flow-edge") &&
    !String(node.attributes.class || "").includes("flow-edge-hit"));
  assert.equal(groups().length, 2, "starter renders two SVG nodes");
  assert.equal(edges().length, 1, "starter connects its trigger to an output");

  const hitLine = svg.children.find(node =>
    String(node.attributes.class || "").includes("flow-edge-hit"));
  hitLine.click();
  controls["flow-remove-edge"].click();
  assert.equal(edges().length, 0, "selected wire can be removed");

  const trigger = groups().find(group => group.dataset.nodeId === "manual-trigger");
  const port = trigger.children.find(node =>
    String(node.attributes.class || "").includes("flow-port") &&
    !String(node.attributes.class || "").includes("flow-input"));
  svg.dispatch("click", {target: port});
  const output = groups().find(group => group.dataset.nodeId === "starter-output");
  svg.dispatch("click", {target: output});
  assert.equal(edges().length, 1, "tap output then target node reconnects the graph");
  assert.equal(controls["flow-validation"].textContent.includes("Client checks pass"), true,
    controls["flow-validation"].textContent);

  const dragged = groups().find(group => group.dataset.nodeId === "manual-trigger");
  svg.dispatch("pointerdown", {pointerId: 1, clientX: 100, clientY: 60, target: dragged});
  svg.dispatch("pointermove", {pointerId: 1, clientX: 200, clientY: 60, target: dragged});
  svg.dispatch("pointerup", {pointerId: 1, target: dragged});
  assert.notEqual(groups().find(group => group.dataset.nodeId === "manual-trigger").attributes.transform,
    "translate(100 60)");
  controls["flow-undo"].click();
  assert.match(groups().find(group => group.dataset.nodeId === "manual-trigger").attributes.transform,
    /translate\(100 60\)/);
  controls["flow-redo"].click();
  assert.notEqual(groups().find(group => group.dataset.nodeId === "manual-trigger").attributes.transform,
    "translate(100 60)");
  controls["flow-undo"].click();

  const viewBeforePinch = svg.attributes.viewBox;
  svg.dispatch("pointerdown", {pointerId: 2, pointerType: "touch", clientX: 180, clientY: 180, target: svg});
  svg.dispatch("pointerdown", {pointerId: 3, pointerType: "touch", clientX: 260, clientY: 260, target: svg});
  svg.dispatch("pointermove", {pointerId: 3, pointerType: "touch", clientX: 290, clientY: 290, target: svg});
  assert.notEqual(svg.attributes.viewBox, viewBeforePinch, "two-pointer pinch pans/zooms the canvas");
  svg.dispatch("pointerup", {pointerId: 2, target: svg});
  svg.dispatch("pointerup", {pointerId: 3, target: svg});
  await new Promise(resolve => setTimeout(resolve, 320));
  const longPressed = groups().find(group => group.dataset.nodeId === "manual-trigger");
  svg.dispatch("pointerdown", {pointerId: 4, pointerType: "touch", clientX: 100, clientY: 60, target: longPressed});
  await new Promise(resolve => setTimeout(resolve, 680));
  assert.equal(controls["flow-sheet"].hidden, false, "long press opens node settings");
  svg.dispatch("pointerup", {pointerId: 4, target: longPressed});

  assert.equal(context.collectFlowErrors(validFlow).length, 0);
  const unsafe = JSON.parse(JSON.stringify(validFlow));
  unsafe.nodes[1].config = {kind: "chat", legal: false};
  assert(context.collectFlowErrors(unsafe).length > 0, "user-editable legal override is rejected");
  const broken = JSON.parse(JSON.stringify(validFlow));
  broken.connections[0].output = "success";
  assert(context.collectFlowErrors(broken).length > 0, "unknown output is rejected");

  controls.paired.value = "test-token";
  await controls["flow-save"].click();
  const saveRequest = apiRequests.find(item => item.path === "/v1/flows" && item.options.method === "POST");
  assert(saveRequest, "saving a starter creates a flow");
  assert.equal(Boolean(saveRequest.options.headers["X-Panel-Token"]), true);
  assert.equal(JSON.stringify(JSON.parse(saveRequest.options.body)).includes("test-token"), false);
  assert(controls["flow-list"].children.some(item =>
    item.children.some(child => String(child.textContent || "").includes("safe"))));
  controls["flow-search"].value = "missing";
  controls["flow-search"].dispatch("input");
  assert(controls["flow-list"].children.some(item => item.textContent === "No matching flows."));
  controls["flow-search"].value = "safe";
  controls["flow-search"].dispatch("input");

  holdRun = true;
  const runPromise = controls["flow-run"].click();
  assert.equal(controls["flow-run"].disabled, true, "run is disabled while the request is in flight");
  await controls["flow-run"].click();
  assert.equal(apiRequests.filter(item => item.path.endsWith("/run")).length, 1,
    "a double click starts only one request");
  resolveRun({ok: false, status: 503, json: async () => ({})});
  await runPromise;
  assert(controls["flow-status"].textContent.includes("no configured flow runner"));
  const firstRun = apiRequests.find(item => item.path.endsWith("/run"));
  assert.equal(Boolean(firstRun.options.headers["Idempotency-Key"]), true);
  assert.equal(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i
    .test(firstRun.options.headers["Idempotency-Key"]), true);
  assert.equal(Boolean(firstRun.options.headers["X-Panel-Token"]), true);
  holdRun = false;
  await controls["flow-run"].click();
  const runRequests = apiRequests.filter(item => item.path.endsWith("/run"));
  assert.equal(runRequests.length, 2);
  assert.equal(Boolean(runRequests[0].options.headers["Idempotency-Key"] &&
    runRequests[0].options.headers["Idempotency-Key"] === runRequests[1].options.headers["Idempotency-Key"]),
    true, "uncertain retry reuses the same idempotency key");

  const rawN8n = {name: "source-label", nodes: [{name: "source-label"}], connections: {}};
  controls["flow-import-file"].files = [{text: async () => JSON.stringify(rawN8n)}];
  await controls["flow-import"].click();
  const importRequest = apiRequests.find(item => item.path === "/v1/flows/import-n8n");
  assert(importRequest, "n8n imports use the agreed endpoint");
  assert.deepEqual(JSON.parse(importRequest.options.body), rawN8n);
  assert(controls["flow-status"].textContent.includes("n8n-nodes-base.unsupported"));
  assert.equal(controls["flow-status"].textContent.includes("source-label"), false);

  importStatus = 422;
  await controls["flow-import"].click();
  assert(controls["flow-status"].textContent.includes("n8n-nodes-base.unsupported"));
  assert(controls["flow-status"].textContent.includes("safe-node-3"));
  assert.equal(controls["flow-status"].textContent.includes("source-label"), false);
  assert.equal(controls["flow-delete"].disabled, true, "422 draft remains unsaved");
  assert.equal(controls["flow-run"].disabled, true, "422 draft cannot run before review/save");
});
"""
        result = subprocess.run(
            ["node", "-e", script, str(UI / "app.js")],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
