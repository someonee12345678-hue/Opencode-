import shutil
import subprocess
import unittest
from pathlib import Path


UI = Path(__file__).resolve().parents[1] / "ui"


class OfflineTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node is needed for the offline test")
    def test_queue_replay_and_conflict(self):
        script = r"""
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
let stored = null, online = false, conflict = false, next = 0;
const sent = [];
const context = {
  localStorage: {
    getItem: () => stored,
    setItem: (_, value) => { stored = value; }
  },
  crypto: {randomUUID: () => `id-${++next}`},
  fetch: async (path, options) => {
    sent.push({path, ...options});
    if (!online) throw new Error("offline");
    return {ok: !conflict, status: conflict ? 409 : 200};
  }
};
vm.runInNewContext(fs.readFileSync(process.argv[1], "utf8"), context);
(async () => {
  const options = {method: "POST", headers: {"X-Panel-Token": "paired-value"},
    body: JSON.stringify({action: "pause"})};
  assert.equal((await context.panelOffline.request("/v1/queue/job/control", options)).queued, true);
  assert.equal((await context.panelOffline.request("/v1/queue/job/control", options)).queued, true);
  assert(!stored.includes("paired-value"));
  online = true;
  conflict = true;
  await context.panelOffline.replay("paired-value");
  assert.equal(context.panelOffline.pending()[0].conflict, 409);
  assert.equal(context.panelOffline.pending().length, 2);
  assert.equal(sent.at(-1).headers["Idempotency-Key"], "id-1");
  conflict = false;
  await context.panelOffline.replay("paired-value");
  assert.equal(context.panelOffline.pending().length, 2);
  context.panelOffline.discard("id-1");
  await context.panelOffline.replay("paired-value");
  assert.equal(context.panelOffline.pending().length, 0);
  assert.equal(sent.at(-1).headers["Idempotency-Key"], "id-2");
  online = false;
  await assert.rejects(() => context.panelOffline.request("/v1/queue/job/control", {
    ...options, body: JSON.stringify({action: "steer", note: "sample note"})
  }), /cannot be queued offline/);
  assert(!stored.includes("sample note"));
  await assert.rejects(() => context.panelOffline.request("//elsewhere", options));
})().catch(error => { console.error(error); process.exitCode = 1; });
"""
        subprocess.run(["node", "-e", script, str(UI / "offline.js")],
                       check=True, capture_output=True, text=True)

    @unittest.skipUnless(shutil.which("node"), "node is needed for the offline test")
    def test_worker_caches_only_panel_gets_and_replays_cached_data(self):
        script = r"""
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const handlers = {}, entries = new Map();
let online = true;
const cache = {
  addAll: async paths => paths.forEach(path => entries.set(path, new Response(path))),
  put: async (request, response) => entries.set(request.url, response),
  match: async request => entries.get(request.url)
};
const context = {
  URL, Response, Headers,
  self: {location: {origin: "https://panel.example"}, addEventListener: (name, fn) => handlers[name] = fn},
  caches: {open: async () => cache, keys: async () => [], delete: async () => {}},
  fetch: async () => {
    if (!online) throw new Error("offline");
    return new Response('{"lanes":[]}', {status: 200});
  }
};
vm.runInNewContext(fs.readFileSync(process.argv[1], "utf8"), context);
(async () => {
  let pending;
  const request = {method: "GET", url: "https://panel.example/v1/queue"};
  handlers.fetch({request, respondWith: value => { pending = value; }});
  assert.equal((await pending).status, 200);
  online = false;
  handlers.fetch({request, respondWith: value => { pending = value; }});
  const cached = await pending;
  assert.equal(cached.headers.get("X-Panel-Offline"), "1");
  assert.equal(await cached.text(), '{"lanes":[]}');
  let intercepted = false;
  for (const other of [
    {method: "POST", url: request.url},
    {method: "GET", url: "https://panel.example/v1/events"},
    {method: "GET", url: "https://other.example/v1/queue"}
  ]) handlers.fetch({request: other, respondWith: () => { intercepted = true; }});
  assert.equal(intercepted, false);
})().catch(error => { console.error(error); process.exitCode = 1; });
"""
        subprocess.run(["node", "-e", script, str(UI / "service-worker.js")],
                       check=True, capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
