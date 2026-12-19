import assert from "node:assert/strict";
import { test } from "node:test";
import { setImmediate as tick } from "node:timers/promises";

function createEvent() {
  let listener;
  return { addListener(callback) { listener = callback; }, emit(value) { listener?.(value); } };
}

test("uses the active web meeting for both streams without creating or stopping it", async () => {
  const onConnect = createEvent();
  const requests = [];
  let activeSession = null;
  let socket;
  let capturePort;
  let captureDenied = false;
  let captureRequested;
  globalThis.chrome = {
    tabCapture: { async getMediaStreamId(options) {
      captureRequested = options;
      if (captureDenied) throw new Error("Capture denied");
      return "test-stream";
    } },
    runtime: {
      id: "test", onConnect,
      getURL: (path) => `chrome-extension://test/${path}`,
      async getContexts() { return [{}]; },
      async sendMessage({ streamId, token }) {
        assert.equal(streamId, "test-stream");
        capturePort = {
          name: "meetlate:tab-audio",
          sender: { id: "test", url: "chrome-extension://test/tab-audio.html" },
          onMessage: createEvent(), onDisconnect: createEvent(), messages: [],
          postMessage(message) { this.messages.push(message); },
          disconnect() { this.onDisconnect.emit(); },
        };
        onConnect.emit(capturePort);
        capturePort.onMessage.emit({ type: "attach", token });
        return { ready: true };
      },
    },
  };
  globalThis.fetch = async (url, options) => {
    requests.push({ url, method: options.method });
    assert.equal(url, "http://127.0.0.1:8000/api/sessions/active");
    assert.equal(options.method ?? "GET", "GET");
    return Response.json(activeSession);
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

  function connect(direction = "outgoing") {
    const port = {
      name: `meetlate:${direction}`,
      sender: { id: "test", frameId: 0, tab: { id: 2 }, url: "https://meet.google.com/abc-defg-hij" },
      onMessage: createEvent(),
      onDisconnect: createEvent(),
      messages: [],
      postMessage(message) { this.messages.push(message); },
    };
    onConnect.emit(port);
    port.onMessage.emit({ type: "start" });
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

  const missing = connect("incoming");
  await tick();
  assert.equal(socket, undefined);
  assert.equal(captureRequested, undefined);
  assert.equal(missing.messages.at(-1).type, "ended");
  assert.match(missing.messages.at(-1).message, /web arayüzünden bir toplantı başlat/);

  activeSession = { id: 27, status: "active", source_language: "en", target_language: "tr", save_transcript: 1 };
  const first = connect();
  await tick();
  assert.equal(socket.url, "ws://127.0.0.1:8000/api/streaming/27/outgoing?early_tts=1");
  frame(first);
  assert.deepEqual(socket.sent, []);
  ready(27);
  frame(first);
  assert.equal(socket.sent[0].byteLength, 1024);
  first.onMessage.emit({ type: "stop", drain: true });
  assert.equal(socket.sent[1], "stop");
  frame(first);
  assert.equal(socket.sent.length, 2);
  socket.receive({ type: "stream_end", reason: "client_stopped" });
  assert.equal(first.messages.at(-1).type, "ended");

  const rejoined = connect();
  await tick();
  assert.equal(socket.url, "ws://127.0.0.1:8000/api/streaming/27/outgoing?early_tts=1");
  ready(27);
  socket.bufferedAmount = 16 * 1024;
  frame(rejoined);
  assert.equal(socket.readyState, 3);
  assert.match(rejoined.messages.at(-1).message, /kuyruğu doldu/);

  // Both directions use one active-session lookup for a new translation run.
  activeSession = { id: 31, status: "active", source_language: "tr", target_language: "en", save_transcript: 0 };
  const requestCount = requests.length;
  const sockets = [];
  const OriginalSocket = globalThis.WebSocket;
  globalThis.WebSocket = class extends OriginalSocket {
    constructor(url) {
      super(url);
      sockets.push(this);
    }
  };
  const incoming = connect("incoming");
  const outgoing = connect();
  await tick();
  assert.deepEqual(sockets.map(({ url }) => url).sort(), [
    "ws://127.0.0.1:8000/api/streaming/31/incoming?early_tts=1",
    "ws://127.0.0.1:8000/api/streaming/31/outgoing?early_tts=1",
  ]);
  assert.deepEqual(captureRequested, { targetTabId: 2 });
  assert.equal(requests.length, requestCount + 1);
  const inSocket = sockets.find(({ url }) => url.endsWith("/incoming?early_tts=1"));
  const outSocket = sockets.find(({ url }) => url.endsWith("/outgoing?early_tts=1"));
  for (const [stream, direction] of [[inSocket, "incoming"], [outSocket, "outgoing"]]) {
    stream.receive({
      type: "stream_ready", session_id: 31, direction,
      sample_rate: 16000, channels: 1, frame_bytes: 1024,
    });
  }
  frame(incoming);
  assert.equal(inSocket.sent.length, 0);
  frame(capturePort);
  frame(outgoing);
  assert.equal(inSocket.sent.length, 1);
  assert.equal(outSocket.sent.length, 1);
  assert.deepEqual(capturePort.messages.map(({ type }) => type), ["ready", "ack"]);
  const wav = new Uint8Array(44);
  wav.set(new TextEncoder().encode("RIFF"));
  wav.set(new TextEncoder().encode("WAVE"), 8);
  function sendWav(stream, direction, part) {
    wav[43] = part;
    stream.receive({ type: "translation_completed", session_id: 31, direction, audio_size: 44, audio_format: "wav" });
    stream.dispatchEvent(new MessageEvent("message", { data: wav.slice().buffer }));
  }
  for (const [stream, direction, panel, player] of [
    [inSocket, "incoming", incoming, capturePort],
    [outSocket, "outgoing", outgoing, outgoing],
  ]) {
    const deliveredParts = () => player.messages.filter(({ type }) => type === "wav")
      .map(({ audio }) => atob(audio).charCodeAt(43));
    for (let part = 1; part <= 8; part++) sendWav(stream, direction, part);
    assert.deepEqual(deliveredParts(), [1, 2, 3]);
    assert.ok(!panel.messages.some(({ type }) => type === "playback_queue_full"));
    sendWav(stream, direction, 9);
    assert.equal(panel.messages.at(-1).type, "playback_queue_full");
    assert.equal(stream.readyState, WebSocket.OPEN);
    player.onMessage.emit({ type: "played" });
    assert.deepEqual(deliveredParts(), [1, 2, 3, 4]);
    sendWav(stream, direction, 10);
    player.onMessage.emit({ type: "playback_dropped" });
    assert.equal(panel.messages.filter(({ type }) => type === "playback_queue_full").length, 2);
    for (let count = 0; count < 5; count++) player.onMessage.emit({ type: "played" });
    assert.deepEqual(deliveredParts(), [1, 2, 3, 4, 5, 6, 7, 8, 10]);
  }
  assert.ok(!incoming.messages.some(({ type }) => type === "wav"));
  incoming.onMessage.emit({ type: "stop", drain: true });
  assert.equal(inSocket.sent.at(-1), "stop");
  inSocket.receive({ type: "stream_end", reason: "client_stopped" });
  frame(outgoing);
  assert.equal(outSocket.sent.length, 2);
  outSocket.receive({ type: "stream_end", reason: "meeting_ended" });
  assert.equal(outSocket.readyState, 3);
  assert.equal(outgoing.messages.at(-1).message, "Meetlate toplantısı sona erdi.");
  assert.equal(requests.length, requestCount + 1);

  // An opted-in backend sends sentence WAVs before the final transcript.
  const earlyIncoming = connect("incoming");
  const earlyOutgoing = connect();
  await tick();
  const newInSocket = sockets.slice(2).find(({ url }) => url.includes("/incoming?"));
  const newOutSocket = sockets.slice(2).find(({ url }) => url.includes("/outgoing?"));
  function sendChunk(stream, direction, segment_id, chunk_index, part) {
    stream.receive({ type: "translation_audio_chunk", session_id: 31, direction,
      segment_id, chunk_index, audio_size: 44, audio_format: "wav" });
    wav[43] = part;
    stream.dispatchEvent(new MessageEvent("message", { data: wav.slice().buffer }));
  }
  for (const [stream, direction, panel, player] of [
    [newInSocket, "incoming", earlyIncoming, capturePort],
    [newOutSocket, "outgoing", earlyOutgoing, earlyOutgoing],
  ]) {
    stream.receive({ type: "stream_ready", session_id: 31, direction,
      sample_rate: 16000, channels: 1, frame_bytes: 1024, early_tts: true });
    const deliveredParts = () => player.messages.filter(({ type }) => type === "wav")
      .map(({ audio }) => atob(audio).charCodeAt(43));
    sendChunk(stream, direction, "early-a", 1, 1);
    assert.deepEqual(deliveredParts(), [1]);
    for (let part = 2; part <= 16; part++) sendChunk(stream, direction, "early-a", part, part);
    assert.deepEqual(deliveredParts(), [1, 2, 3, 4, 5, 6]);
    assert.ok(!panel.messages.some(({ type }) => type === "playback_queue_full"));
    sendChunk(stream, direction, "early-a", 17, 17);
    assert.equal(panel.messages.at(-1).type, "playback_queue_full");
    const failure = { type: "translation_failed", direction, segment_id: "early-a", audio_count: 17, partial_audio: true };
    stream.receive(failure);
    assert.deepEqual(panel.messages.at(-1), failure);
    assert.equal(stream.readyState, WebSocket.OPEN);

    player.onMessage.emit({ type: "played" });
    sendChunk(stream, direction, "early-b", 1, 18);
    const result = { type: "translation_completed", session_id: 31, direction, segment_id: "early-b", audio_count: 1,
      original_text: "Merhaba", translated_text: "Hello", transcript_id: 12 };
    stream.receive(result);
    assert.deepEqual(panel.messages.at(-1), result);
    for (let count = 0; count < 16; count++) player.onMessage.emit({ type: "played" });
    assert.deepEqual(deliveredParts(), [...Array.from({ length: 16 }, (_, index) => index + 1), 18]);
    assert.equal(stream.readyState, WebSocket.OPEN);

    // Leave audio pending and queued on meeting end or mid-pair connection loss.
    for (let part = 1; part <= 8; part++) sendChunk(stream, direction, "early-c", part, part + 18);
    const beforeClose = deliveredParts();
    if (direction === "incoming") {
      stream.receive({ type: "stream_end", reason: "meeting_ended" });
      assert.equal(panel.messages.at(-1).message, "Meetlate toplantısı sona erdi.");
    } else {
      stream.receive({ type: "translation_audio_chunk", session_id: 31, direction, segment_id: "early-c",
        chunk_index: 9, audio_size: 44, audio_format: "wav" });
      stream.dispatchEvent(new CloseEvent("close", { code: 1000 }));
    }
    assert.equal(panel.messages.at(-1).type, "ended");
    player.onMessage.emit({ type: "played" });
    stream.dispatchEvent(new MessageEvent("message", { data: wav.slice().buffer }));
    assert.deepEqual(deliveredParts(), beforeClose);
  }
  const restarted = connect();
  await tick();
  ready(31);
  assert.ok(!restarted.messages.some(({ type }) => type === "wav"));
  sendChunk(socket, "outgoing", "early-a", 1, 1);
  restarted.onMessage.emit({ type: "stop", drain: true });
  sendChunk(socket, "outgoing", "early-a", 2, 2);
  socket.receive({ type: "translation_completed", session_id: 31, direction: "outgoing", segment_id: "early-a", audio_count: 2 });
  assert.equal(restarted.messages.filter(({ type }) => type === "wav").length, 1);
  socket.receive({ type: "stream_end", reason: "client_stopped" });
  assert.equal(restarted.messages.at(-1).type, "ended");

  captureDenied = true;
  const failed = connect("incoming");
  await tick();
  assert.equal(failed.messages.at(-1).type, "ended");
  assert.match(failed.messages.at(-1).message, /sekmesinin sesi açılamadı/);

  assert.ok(requests.every(({ method }) => (method ?? "GET") === "GET"));
});
