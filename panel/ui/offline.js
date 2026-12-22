"use strict";

(() => {
  const storageKey = "panel-offline-actions-v1";
  let replaying = null;
  let sending = false;

  function load() {
    const value = localStorage.getItem(storageKey);
    const items = value ? JSON.parse(value) : [];
    if (!Array.isArray(items)) throw new Error("Offline action queue is invalid.");
    return items;
  }

  function save(items) {
    localStorage.setItem(storageKey, JSON.stringify(items));
  }

  function notify(items) {
    if (typeof dispatchEvent === "function" && typeof CustomEvent === "function") {
      dispatchEvent(new CustomEvent("panel-offline-queue", {detail: items.map(
        ({id, path, conflict}) => ({id, path, conflict}))}));
    }
  }

  function headers(token, id) {
    return {"Content-Type": "application/json", "X-Panel-Token": token,
      "Idempotency-Key": id};
  }

  async function request(path, options) {
    if (!/^\/v1\/(?:approvals(?:\/[^/?]+)?|queue\/[^/?]+\/(?:control|takeover))$/.test(path) ||
        options.method !== "POST" || typeof options.body !== "string") {
      throw new Error("This action cannot be queued offline.");
    }
    const id = crypto.randomUUID();
    const item = {id, path, body: options.body, conflict: false};
    const token = options.headers["X-Panel-Token"];
    const items = load();
    if (path.endsWith("/control") && JSON.parse(options.body).action === "steer") {
      if (items.length || sending || replaying) {
        throw new Error("Steering cannot be queued; resolve pending actions first.");
      }
      sending = true;
      let response;
      try {
        response = await fetch(path, {...options, headers: {...options.headers, ...headers(token, id)}});
      } catch (_) {
        throw new Error("Steering cannot be queued offline; retry when connected.");
      } finally {
        sending = false;
      }
      if (response.ok) await replay(token);
      return response;
    }
    if (items.length >= 100) throw new Error("Offline action queue is full.");
    items.push(item);
    save(items);
    notify(items);
    if (items.length > 1 || replaying || sending) return {ok: true, status: 202, queued: true};
    sending = true;
    let response;
    try {
      response = await fetch(path, {...options, headers: {...options.headers, ...headers(token, id)}});
    } catch (_) {
      sending = false;
      return {ok: true, status: 202, queued: true};
    }
    try {
      let remaining = load();
      if (response.status === 409 || response.status >= 500) {
        const entry = remaining.find(entry => entry.id === id);
        if (entry) entry.conflict = response.status;
      } else {
        remaining = remaining.filter(entry => entry.id !== id);
      }
      save(remaining);
      notify(remaining);
    } finally {
      sending = false;
    }
    if (response.ok) await replay(token);
    return response;
  }

  async function replay(token) {
    if (!token) {
      notify(load());
      return;
    }
    if (replaying) return replaying;
    if (sending) return;
    replaying = (async () => {
      let items = load();
      while (items.length && !items[0].conflict) {
        const item = items[0];
        let response;
        try {
          response = await fetch(item.path, {method: "POST",
            headers: headers(token, item.id), body: item.body});
        } catch (_) {
          break;
        }
        if (response.ok) {
          items = load().filter(entry => entry.id !== item.id);
        } else if (response.status >= 400 && response.status < 500 && response.status !== 401) {
          items = load();
          const entry = items.find(entry => entry.id === item.id);
          if (entry) entry.conflict = response.status;
        } else {
          break;
        }
        save(items);
        notify(items);
      }
      notify(items);
    })();
    try {
      await replaying;
    } finally {
      replaying = null;
    }
  }

  function discard(id) {
    const items = load().filter(item => item.id !== id);
    save(items);
    notify(items);
  }

  globalThis.panelOffline = {request, replay, discard, pending: load};
  if (typeof navigator !== "undefined" && "serviceWorker" in navigator) {
    navigator.serviceWorker.register("/service-worker.js").catch(() => {});
  }
})();
