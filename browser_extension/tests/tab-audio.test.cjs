const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { runInNewContext } = require("node:vm");
const { test } = require("node:test");

test("tab capture requests audio only and plays only returned translation in the extension document", async () => {
  const calls = [];
  let listener;
  let onMessage;
  let onDisconnect;
  let onFrame;
  const track = { addEventListener() {}, stop() { calls.push("stop-track"); } };
  const stream = { getAudioTracks: () => [track], getTracks: () => [track] };
  const port = {
    onMessage: { addListener(callback) { onMessage = callback; } },
    onDisconnect: { addListener(callback) { onDisconnect = callback; } },
    postMessage(event) { calls.push(event.type); },
    disconnect() { calls.push("disconnect"); },
  };
  const context = {
    chrome: { runtime: {
      id: "test",
      getURL: (path) => `chrome-extension://test/${path}`,
      onMessage: { addListener(callback) { listener = callback; } },
      connect({ name }) { assert.equal(name, "meetlate:tab-audio"); return port; },
    } },
    navigator: { mediaDevices: { async getUserMedia(options) {
      assert.equal(options.video, false);
      assert.equal(options.audio.mandatory.chromeMediaSource, "tab");
      assert.equal(options.audio.mandatory.chromeMediaSourceId, "stream");
      return stream;
    } } },
    MeetlateAudioPayload: { encode: () => "pcm", decode: (audio) => audio, isWav: () => true },
    MeetlateLiveAudio: class {
      constructor(output) { assert.equal(output, "local"); }
      context = { async resume() { calls.push("resume"); } };
      async prepare(url, tracks, callback) {
        assert.match(url, /pcm-worklet\.js$/);
        assert.equal(tracks[0], track);
        onFrame = callback;
        calls.push("prepare");
      }
      start() { calls.push("start"); }
      acknowledgeFrame() { calls.push("credit"); }
      enqueue(wav, ended) {
        if (wav === "overflow") return false;
        assert.equal(wav, "translation"); calls.push("play-translation"); ended(); return true;
      }
      close() { calls.push("close-route"); }
    },
  };
  runInNewContext(readFileSync(require.resolve("../audio/tab-audio.js"), "utf8"), context);
  const message = { type: "meetlate:prepare-tab-audio", streamId: "stream", token: "token" };
  listener(message, { id: "test", tab: { id: 5 } }, () => assert.fail("A tab must not start offscreen capture"));
  assert.deepEqual(calls, []);
  const reply = await new Promise((resolve) => listener(message, { id: "test" }, resolve));
  assert.equal(reply.ready, true);
  assert.deepEqual(calls, ["attach", "resume", "prepare"]);
  onMessage({ type: "ready" });
  onFrame(new ArrayBuffer(1024));
  onMessage({ type: "ack" });
  onMessage({ type: "wav", audio: "translation" });
  onMessage({ type: "wav", audio: "overflow" });
  onDisconnect();
  assert.deepEqual(calls.slice(3), ["start", "pcm", "credit", "play-translation", "played", "playback_dropped",
    "disconnect", "close-route", "stop-track"]);
});
