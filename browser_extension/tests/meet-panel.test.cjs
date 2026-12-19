const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { runInNewContext } = require("node:vm");
const { test } = require("node:test");

function event() {
  let callback;
  return { addListener(listener) { callback = listener; }, emit(value) { callback?.(value); } };
}

class Element {
  constructor(tagName) { this.tagName = tagName; }
  children = [];
  listeners = new Map();
  classList = { toggle() {} };
  append(...children) { this.children.push(...children); }
  setAttribute() {}
  focus() {}
  addEventListener(type, listener) { this.listeners.set(type, listener); }
  click() { this.listeners.get("click")({ isTrusted: true }); }
  find(predicate) {
    if (predicate(this)) return this;
    for (const child of this.children) {
      const found = child.find?.(predicate);
      if (found) return found;
    }
  }
}

test("the panel starts and stops both directions with one button", () => {
  const body = new Element();
  const messages = [];
  const ports = new Map();
  const runtimeMessage = event();
  const windowMessage = event();
  const origin = "https://meet.google.com";
  const runId = "11111111-1111-4111-8111-111111111111";
  const window = {
    addEventListener(type, listener) { if (type === "message") windowMessage.addListener(listener); },
    postMessage(message) { messages.push(message); },
  };
  window.top = window;
  runInNewContext(readFileSync(require.resolve("../meet-panel.js"), "utf8"), {
    window, location: { origin, pathname: "/abc-defg-hij" },
    document: { body, createElement: (tag) => new Element(tag) }, MeetlateAudioPayload: {},
    setTimeout: () => 1, setInterval: () => 1, clearTimeout() {}, clearInterval() {},
    crypto: { randomUUID: () => runId },
    chrome: { runtime: {
      id: "test", getURL: (path) => `chrome-extension://test/${path}`,
      onMessage: { addListener(listener) { runtimeMessage.handle = listener; } },
      connect({ name }) {
        const port = { onMessage: event(), onDisconnect: event(), sent: [],
          postMessage(message) { this.sent.push(message); }, disconnect() {} };
        ports.set(name, port);
        return port;
      },
    } },
  });
  const tell = (data) => windowMessage.emit({ source: window, origin, data });
  runtimeMessage.handle({ type: "meetlate:open-panel" }, { id: "test", url: "chrome-extension://test/popup.html" },
    (opened) => assert.equal(opened, true));
  tell({ channel: "meetlate:status", status: "idle", detail: "" });
  assert.equal(body.find((node) => ["select", "input"].includes(node.tagName)), undefined);
  const action = body.find((node) => node.textContent === "Çeviriyi başlat");
  action.click();
  const incoming = ports.get("meetlate:incoming");
  assert.deepEqual({ ...incoming.sent[0] }, { type: "start" });
  assert.equal(messages.at(-1).type, "prepare");
  incoming.onMessage.emit({ type: "ready" });
  assert.equal(messages.at(-1).type, "prepare");

  tell({ channel: "meetlate:media", type: "prepared", runId });
  const outgoing = ports.get("meetlate:outgoing");
  assert.deepEqual({ ...outgoing.sent[0] }, { type: "start" });
  outgoing.onMessage.emit({ type: "ready" });
  assert.equal(messages.at(-1).type, "start");
  tell({ channel: "meetlate:status", status: "live", detail: "" });
  assert.equal(action.textContent, "Çeviriyi durdur");
  incoming.onMessage.emit({ type: "playback_queue_full" });
  incoming.onMessage.emit({ type: "playback_queue_full" });
  assert.ok(body.find((node) => /Atlanan ses parçası: 2/.test(node.textContent)));
  outgoing.onMessage.emit({ type: "translation_failed", partial_audio: true });
  assert.ok(body.find((node) => /kısmen çevrildi/.test(node.textContent)));
  incoming.onMessage.emit({ type: "translation_completed", transcript_id: 12 });
  assert.equal(messages.at(-1).type, "start");
  outgoing.onMessage.emit({ type: "translation_completed", transcript_error: "Transcript could not be saved" });
  assert.ok(body.find((node) => /konuşma dökümü kaydedilemedi/.test(node.textContent)));
  assert.equal(action.textContent, "Çeviriyi durdur");
  action.click();
  assert.equal(incoming.sent.at(-1).type, "stop");
  assert.equal(outgoing.sent.at(-1).type, "stop");
  assert.equal(messages.at(-1).type, "stop");
  incoming.onMessage.emit({ type: "ended", message: "Durduruldu." });
  assert.equal(action.disabled, true);
  tell({ channel: "meetlate:status", status: "silent", detail: "" });
  outgoing.onMessage.emit({ type: "ended", message: "Durduruldu." });
  assert.equal(action.textContent, "Toplantı mikrofonuna dön");
});
