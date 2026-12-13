import assert from "node:assert/strict";
import { test } from "node:test";
import { setImmediate as tick } from "node:timers/promises";

function createEvent() {
  let listener;
  return { addListener(callback) { listener = callback; }, emit(value) { listener?.(value); } };
}

test("drains an owned stream and leaves a borrowed session open if PCM overflows", async () => {
  const onConnect = createEvent();
  const requests = [];
  let conflict = false;
  let socket;
  globalThis.chrome = { runtime: { id: "test", onConnect } };
  globalThis.fetch = async (url, options) => {
    requests.push({ url, method: options.method });
    if (url.endsWith("/models/status")) {
      return Response.json({ status: "ready", configuration: { source_language: "tr", target_language: "en" } });
    }
    if (url.endsWith("/sessions/start")) {
      assert.deepEqual(JSON.parse(options.body), {
        title: "Meetlate – Google Meet", source_language: "tr", target_language: "en",
        save_transcript: 0, generate_report: 0,
      });
      return Response.json({ id: 22 }, { status: conflict ? 409 : 201 });
    }
    if (url.endsWith("/sessions/active")) {
      return Response.json({ id: 27, status: "active", source_language: "tr", target_language: "en", save_transcript: 0 });
    }
    return Response.json({ status: "completed" });
  };
  globalThis.WebSocket = class extends EventTarget {
    static OPEN = 1;
    readyState = 1;
    bufferedAmount = 0;
    sent = [];
    constructor(url) {
      super();
      this.url = url;
      socket = this;
    }
    receive(event) { this.dispatchEvent(new MessageEvent("message", { data: JSON.stringify(event) })); }
    send(message) { this.sent.push(message); }
    close() { this.readyState = 3; }
  };
  await import("../transport/background.mjs");
  const { encode } = globalThis.MeetlateAudioPayload;

  function connect() {
    const port = {
      name: "meetlate:outgoing",
      sender: { id: "test", frameId: 0, tab: { id: 2 }, url: "https://meet.google.com/abc-defg-hij" },
      onMessage: createEvent(),
      onDisconnect: createEvent(),
      messages: [],
      postMessage(message) { this.messages.push(message); },
    };
    onConnect.emit(port);
    port.onMessage.emit({ type: "start", source: "tr" });
    return port;
  }
  function ready(id) {
    socket.receive({
      type: "stream_ready", session_id: id, direction: "outgoing",
      sample_rate: 16000, channels: 1, frame_bytes: 1024,
    });
  }
  function frame(port) {
    port.onMessage.emit({ type: "pcm", audio: encode(new ArrayBuffer(1024)) });
  }

  const owned = connect();
  await tick();
  assert.equal(socket.url, "ws://127.0.0.1:8000/api/streaming/22/outgoing");
  frame(owned);
  assert.deepEqual(socket.sent, []);
  ready(22);
  frame(owned);
  assert.equal(socket.sent[0].byteLength, 1024);
  owned.onMessage.emit({ type: "stop", drain: true });
  assert.equal(socket.sent[1], "stop");
  frame(owned);
  assert.equal(socket.sent.length, 2);
  socket.receive({ type: "stream_end", reason: "client_stopped" });
  await tick();
  assert.equal(owned.messages.at(-1).type, "ended");
  assert.ok(requests.some(({ url, method }) => url.endsWith("/sessions/22/stop") && method === "POST"));

  conflict = true;
  const borrowed = connect();
  await tick();
  assert.equal(socket.url, "ws://127.0.0.1:8000/api/streaming/27/outgoing");
  ready(27);
  socket.bufferedAmount = 16 * 1024;
  frame(borrowed);
  await tick();
  assert.equal(socket.readyState, 3);
  assert.match(borrowed.messages.at(-1).message, /kuyruğu doldu/);
  assert.ok(!requests.some(({ url }) => url.endsWith("/sessions/27/stop")));
});
