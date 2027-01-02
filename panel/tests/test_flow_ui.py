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
    def test_flows_is_not_a_bottom_tab_but_keeps_local_canvas_and_import_controls(self):
        page = FlowPage()
        page.feed((UI / "index.html").read_text())
        self.assertIsNone(page.flow_tab)
        self.assertTrue(page.flow_section)
        self.assertIn('id="flows-tab"', (UI / "index.html").read_text())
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
  "projects", "bots", "fix-it", "conductor", "health", "context", "flows", "slips"];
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
  "flow-name", "flow-declarations", "flow-validation", "flow-interaction", "flow-connections", "flow-source",
  "flow-starter-file", "flow-starter-file-load",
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
const intervals = [];
const eventListeners = {};
let holdRun = false;
let resolveRun;
let importStatus = 201;
let importSaved = true;
let runRecords = [];
let approvalStatus = 403;
let approvalRequests = [];
let importedFlow = JSON.parse(JSON.stringify(validFlow));
importedFlow.id = "imported-flow";
importedFlow.name = "Imported flow";
importedFlow.nodes = [
  {id: "start", kind: "trigger_manual", config: {}, position: {x: 0, y: 0}},
  {id: "gate", kind: "approval", config: {approval: "panel"}, position: {x: 1, y: 0}},
  {id: "out", kind: "output", config: {kind: "chat"}, position: {x: 2, y: 0}}
];
importedFlow.connections = [
  {source: "start", target: "gate", output: "triggered"},
  {source: "gate", target: "out", output: "approved"},
  {source: "gate", target: "out", output: "rejected"},
  {source: "gate", target: "out", output: "stalled"}
];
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
    if (path.startsWith("/v1/approvals/")) {
      approvalRequests.push({path, options});
      return {ok: approvalStatus === 200, status: approvalStatus, json: async () => ({})};
    }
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
      ], saved: importSaved})};
    }
    if (path.endsWith("/run")) {
      if (holdRun) return new Promise(resolve => { resolveRun = resolve; });
      return {ok: false, status: 503, json: async () => ({})};
    }
    if (path.endsWith("/runs")) return {ok: true, json: async () => ({runs: runRecords})};
    if (path.startsWith("/v1/flows/")) return {ok: true, json: async () => ({flow: validFlow})};
    return {ok: false, status: 404, json: async () => ({})};
  },
  EventSource: class { addEventListener(name, callback) { eventListeners[name] = callback; } },
  setInterval: (callback, delay) => { intervals.push({callback, delay}); },
  setTimeout,
  clearTimeout,
  Math,
  URL,
  console
};
vm.runInNewContext(fs.readFileSync(process.argv[1], "utf8"), context);
setImmediate(async () => {
  const fixtureDir = process.argv[2];
  for (const name of ["starter-copilot-issue", "starter-legal-engine-build",
    "starter-phone-coding-scraping-report"]) {
    const source = JSON.parse(fs.readFileSync(`${fixtureDir}/${name}.json`, "utf8"));
    controls["flow-starter-file"].files = [{size: 1000, text: async () => JSON.stringify(source)}];
    await controls["flow-starter-file-load"].click();
    assert.equal(controls["flow-name"].value, source.name);
    assert.equal(controls["flow-run"].disabled, true, "starter loads as an unsaved draft");
    assert.equal(controls["flow-delete"].disabled, true);
    assert(controls["flow-status"].textContent.includes("nothing has run"));
    assert.equal(controls["flow-canvas"].children.filter(node =>
      String(node.attributes.class || "").includes("flow-canvas-node")).length, source.nodes.length);
    assert.equal(controls["flow-declarations"].textContent.includes("engine=legal-engine"),
      source.engine === "legal-engine");
    const draft = vm.runInNewContext("currentFlow", context);
    assert.notEqual(draft.id, source.id, "starter gets an independent ID");
    assert.equal(draft.engine, source.engine);
    assert.deepEqual(JSON.parse(JSON.stringify(draft.connections)), source.connections);
    assert.deepEqual(JSON.parse(JSON.stringify(draft.nodes.map(node => node.config))),
      source.nodes.map(node => node.config));
  }
  const editorName = controls["flow-name"].value;
  controls["flow-starter-file"].files = [{size: 20, text: async () => "not JSON"}];
  await controls["flow-starter-file-load"].click();
  assert.equal(controls["flow-name"].value, editorName, "invalid file preserves editor");
  assert(controls["flow-status"].textContent.includes("not changed"));
  controls["flow-starter-file"].files = [{size: 512 * 1024 + 1,
    text: async () => { throw Error("must not read"); }}];
  await controls["flow-starter-file-load"].click();
  assert(controls["flow-status"].textContent.includes("too large"));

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
  for (const [field, value] of [["engine", "legal-engine"], ["job", "legal"]]) {
    const declared = JSON.parse(JSON.stringify(validFlow));
    declared[field] = value;
    assert.equal(context.collectFlowErrors(declared).length, 0, "valid flow declaration accepted");
    declared[field] = "not-legal";
    assert(context.collectFlowErrors(declared).length, "unsupported flow declaration rejected");
  }
  const declaredTask = {id: "task-flow", name: "task", version: "flow/1",
    nodes: [validFlow.nodes[0],
      {id: "task", kind: "task", config: {kind: "chat", payload: {prompt: "hello"},
        engine: "legal-engine", job: "legal"}, position: {x: 1, y: 0}},
      validFlow.nodes[1]],
    connections: [{source: "start", target: "task", output: "triggered"},
      ...["success", "failed", "needs_approval", "stalled"].map(output =>
        ({source: "task", target: "out", output}))]};
  assert.equal(context.collectFlowErrors(declaredTask).length, 0);
  assert(context.configKeysValid(declaredTask.nodes[1]), "declared task settings remain editable");
  declaredTask.nodes[1].config.job = "nonlegal";
  assert(context.collectFlowErrors(declaredTask).length, "unsupported task declaration rejected");
  declaredTask.nodes[1].config.job = null;
  assert(context.collectFlowErrors(declaredTask).length, "null task declaration rejected");
  declaredTask.nodes[1].config.job = "legal";
  declaredTask.nodes[1].config.engine = false;
  assert(context.collectFlowErrors(declaredTask).length, "false task declaration rejected");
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
  controls["flow-import-file"].files[0].size = 512 * 1024 + 1;
  await controls["flow-import"].click();
  assert(controls["flow-status"].textContent.includes("maximum 512 KiB"));
  assert.equal(apiRequests.filter(item => item.path === "/v1/flows/import-n8n").length, 0,
    "oversized n8n files are rejected before upload");
  controls["flow-import-file"].files[0].size = 100;
  importSaved = false;
  await controls["flow-import"].click();
  assert(controls["flow-status"].textContent.includes("Import failed"));
  importSaved = true;
  await controls["flow-import"].click();
  const importRequest = apiRequests.find(item => item.path === "/v1/flows/import-n8n");
  assert(importRequest, "n8n imports use the agreed endpoint");
  assert.deepEqual(JSON.parse(importRequest.options.body), rawN8n);
  assert.equal(Boolean(importRequest.options.headers["X-Panel-Token"]), true);
  assert(controls["flow-status"].textContent.includes("n8n-nodes-base.unsupported"));
  assert.equal(controls["flow-status"].textContent.includes("source-label"), false);
  assert.equal(controls["flow-delete"].disabled, false, "successful import is stored");

  runRecords = [{
    run_id: "run-approval-1", flow_id: "imported-flow", status: "needs_approval",
    node_id: "gate", waiting_node: "gate", updated: "2026-12-22T08:00:00Z",
    nodes: [
      {node_id: "start", kind: "trigger_manual", state: "done", output: "triggered"},
      {node_id: "gate", kind: "approval", state: "waiting",
        job_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"},
      {node_id: "out", kind: "output", state: "started"}
    ]
  }];
  context.selectScreen("flows");
  assert.equal(sections.flows.hidden, false, "live run events are tested while Map › Flows is open");
  const readsBeforeRuntimeEvent = apiRequests.filter(item =>
    item.path === "/v1/flows/imported-flow/runs").length;
  await eventListeners.flow_run_changed();
  assert(apiRequests.filter(item => item.path === "/v1/flows/imported-flow/runs").length >
    readsBeforeRuntimeEvent, "runtime run-change events refresh the live run view");
  const approvalNode = controls["flow-canvas"].children.find(group =>
    group.dataset.nodeId === "gate");
  assert(String(approvalNode.attributes.class).includes("run-approval"),
    "approval-required run nodes are highlighted on the canvas");
  assert(approvalNode.children.some(item => item.textContent === "Approval required"));
  const jobId = runRecords[0].nodes[1].job_id;
  delete runRecords[0].nodes[1].job_id;
  await context.refreshFlowRuns();
  const unboundApproval = controls["flow-runs"].children.find(item =>
    item.className === "flow-run-details").children.find(item => item.className === "flow-run-approval");
  assert.equal(unboundApproval.children.length, 1, "no decision is offered without a bound job");
  runRecords[0].nodes[1].job_id = jobId;
  await context.refreshFlowRuns();
  const approvalNotice = controls["flow-runs"].children.find(item =>
    item.className === "flow-run-details");
  const approvalBox = approvalNotice.children.find(item => item.className === "flow-run-approval");
  assert(approvalBox.children[0].textContent.includes("does not mean execution completed"));
  const buttons = approvalBox.children[1].children;
  controls.paired.value = "";
  await buttons[0].click();
  assert.equal(approvalRequests.length, 0, "decision requires token");
  controls.paired.value = "test-token";
  controls.sample.checked = true;
  await buttons[0].click();
  assert.equal(approvalRequests.length, 0, "sample mode never decides");
  controls.sample.checked = false;
  await buttons[0].click();
  assert(controls["flow-status"].textContent.includes("not verified"));
  assert.equal(approvalRequests[0].path, "/v1/approvals/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa");
  assert.equal(approvalRequests[0].options.headers["X-Panel-Token"], controls.paired.value);
  assert.deepEqual(JSON.parse(approvalRequests[0].options.body), {action: "approve"});
  approvalStatus = 200;
  const currentApproval = controls["flow-runs"].children.find(item =>
    item.className === "flow-run-details").children.find(item => item.className === "flow-run-approval");
  await currentApproval.children[1].children[1].click();
  assert.deepEqual(JSON.parse(approvalRequests[1].options.body), {action: "decline"});
  assert(controls["flow-status"].textContent.includes("Execution has not been confirmed"));
  const decidedApproval = controls["flow-runs"].children.find(item =>
    item.className === "flow-run-details").children.find(item => item.className === "flow-run-approval");
  assert.equal(decidedApproval.children.length, 1, "recorded decisions cannot be repeated on stale state");
  assert(intervals.some(item => item.delay === 5000),
    "active run state is scheduled for five-second refresh");

  importStatus = 422;
  await controls["flow-import"].click();
  assert(controls["flow-status"].textContent.includes("n8n-nodes-base.unsupported"));
  assert(controls["flow-status"].textContent.includes("safe-node-3"));
  assert.equal(controls["flow-status"].textContent.includes("source-label"), false);
  assert.equal(controls["flow-delete"].disabled, true, "422 draft remains unsaved");
  assert.equal(controls["flow-run"].disabled, true, "422 draft cannot run before review/save");

  declaredTask.engine = "legal-engine";
  declaredTask.job = "legal";
  declaredTask.nodes[1].config.engine = "legal-engine";
  declaredTask.nodes[1].config.job = "legal";
  controls["flow-starter-file"].files = [{size: 1000, text: async () => JSON.stringify(declaredTask)}];
  await controls["flow-starter-file-load"].click();
  controls["flow-name"].value = "renamed declared flow";
  controls["flow-name"].onchange();
  context.openFlowSheet("task");
  const prompt = controls["flow-sheet-content"].children.find(node =>
    node.attributes["aria-label"] === "task prompt");
  assert(prompt, "declared task can be edited");
  prompt.value = "edited prompt";
  prompt.dispatch("change");
  await controls["flow-save"].click();
  const savedDeclared = apiRequests.filter(item =>
    item.path === "/v1/flows" && item.options.method === "POST").at(-1);
  const savedDocument = JSON.parse(savedDeclared.options.body);
  assert.equal(savedDocument.engine, "legal-engine");
  assert.equal(savedDocument.job, "legal");
  assert.equal(savedDocument.nodes[1].config.engine, "legal-engine");
  assert.equal(savedDocument.nodes[1].config.job, "legal");
  assert.equal(savedDocument.nodes[1].config.payload.prompt, "edited prompt");
});
"""
        result = subprocess.run(
            ["node", "-e", script, str(UI / "app.js"), str(UI.parent / "fixtures" / "flows")],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
