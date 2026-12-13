const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { resolve } = require("node:path");
const { test } = require("node:test");
const { setTimeout: delay } = require("node:timers/promises");
const { runInNewContext } = require("node:vm");

const hook = readFileSync(resolve(__dirname, "../meet-hook.js"), "utf8");

function fixture() {
  class Track extends EventTarget {
    constructor(deviceId) {
      super();
      this.deviceId = deviceId;
      this.kind = "audio";
      this.readyState = "live";
      this.enabled = true;
      this.muted = false;
    }
    getSettings() {
      return { deviceId: this.deviceId, groupId: this.deviceId && "device-group" };
    }
  }
  class Sender {
    async replaceTrack(track) { this.track = track; }
  }
  class Peer extends EventTarget {
    connectionState = "connected";
    transceivers = [];
    getTransceivers() { return this.transceivers; }
  }
  class WavRoute {
    track = new Track("synthetic-device");
    context = Object.assign(new EventTarget(), { resume: async () => {}, state: "running" });
    async prepare() {}
    play(onEnd) { this.onEnd = onEnd; }
    close() {
      this.track.enabled = false;
      this.track.readyState = "ended";
    }
  }

  const location = { origin: "https://meet.google.com", pathname: "/abc-defg-hij" };
  const navigator = { userActivation: { isActive: true } };
  const messages = [];
  const handlers = new Map();
  const window = {
    RTCPeerConnection: Peer,
    addEventListener: (type, fn) => handlers.set(type, fn),
    postMessage: (message) => messages.push(message),
  };
  runInNewContext(hook, {
    MeetlateWav: { WavRoute, isWav: () => true }, RTCRtpSender: Sender, window, location, navigator,
    AbortController, DOMException, setInterval, clearInterval, setTimeout, clearTimeout,
  });

  function connect() {
    const peer = new window.RTCPeerConnection();
    const sender = new Sender();
    const original = new Track("device");
    sender.track = original;
    peer.transceivers.push({ sender, currentDirection: "sendrecv" });
    return { peer, sender, original };
  }
  return {
    ...connect(), connect, Track, navigator, location,
    status: () => messages.at(-1)?.status,
    async command(type, source = window, origin = location.origin) {
      handlers.get("message")({
        source, origin, data: { channel: "meetlate:wav-command", type, wav: new ArrayBuffer(44) },
      });
      await new Promise(setImmediate);
    },
  };
}

test("replaces one mic, stops silently, restores only on an activated command", async () => {
  const meet = fixture();
  await meet.command("play");
  assert.equal(meet.status(), "playing");
  const synthetic = meet.sender.track;
  assert.notEqual(synthetic, meet.original);
  await meet.command("stop");
  assert.equal(meet.status(), "silent");
  assert.equal(meet.sender.track, synthetic);
  assert.equal(synthetic.readyState, "ended");
  meet.navigator.userActivation.isActive = false;
  await meet.command("restore");
  assert.equal(meet.sender.track, synthetic);
  meet.navigator.userActivation.isActive = true;
  await meet.command("restore");
  assert.equal(meet.sender.track, meet.original);
  assert.equal(meet.status(), "idle");
});

test("mute and connection loss both cut the synthetic track", async () => {
  for (const signal of ["mute", "connectionstatechange"]) {
    const meet = fixture();
    await meet.command("play");
    const synthetic = meet.sender.track;
    if (signal === "mute") {
      meet.original.muted = true;
      meet.original.dispatchEvent(new Event(signal));
    } else {
      meet.peer.connectionState = "disconnected";
      meet.peer.dispatchEvent(new Event(signal));
    }
    assert.equal(synthetic.readyState, "ended");
    assert.equal(meet.status(), "silent");
    await meet.command("restore");
    if (signal === "mute") {
      assert.equal(meet.sender.track, meet.original);
      assert.equal(meet.original.muted, true);
    } else {
      assert.equal(meet.sender.track, synthetic);
      meet.peer.connectionState = "connected";
      await meet.command("restore");
      assert.equal(meet.sender.track, meet.original);
    }
    assert.equal(meet.status(), "idle");
  }
});

test("device changes stay silent until the user selects the new microphone", async () => {
  const meet = fixture();
  await meet.command("play");
  const synthetic = meet.sender.track;
  const replacement = new meet.Track("different-device");
  await meet.sender.replaceTrack(replacement);
  assert.equal(synthetic.readyState, "ended");
  assert.equal(meet.sender.track, null);
  assert.equal(meet.status(), "silent");
  await meet.command("restore");
  assert.equal(meet.sender.track, replacement);
  await meet.command("play");
  assert.equal(meet.status(), "playing");
  assert.notEqual(meet.sender.track, replacement);
  await meet.command("stop");
});

test("returning after Meet detaches a muted microphone leaves the sender muted", async () => {
  const meet = fixture();
  await meet.command("play");
  await meet.sender.replaceTrack(null);
  await meet.command("restore");
  assert.equal(meet.sender.track, null);
  assert.equal(meet.status(), "idle");
  await meet.sender.replaceTrack(meet.original);
  await meet.command("play");
  assert.equal(meet.status(), "playing");
  await meet.command("stop");
});

test("a new connection after rejoining can be used in the same page", async () => {
  const meet = fixture();
  await meet.command("play");
  const oldTrack = meet.sender.track;
  meet.peer.connectionState = "closed";
  meet.peer.dispatchEvent(new Event("connectionstatechange"));
  const rejoined = meet.connect();
  await meet.command("restore");
  assert.equal(meet.sender.track, oldTrack);
  assert.equal(oldTrack.readyState, "ended");
  await meet.command("play");
  assert.equal(meet.status(), "playing");
  assert.notEqual(rejoined.sender.track, rejoined.original);
  await meet.command("stop");
});

test("waits briefly for a negotiating microphone instead of requiring a reload", async () => {
  const meet = fixture();
  meet.peer.connectionState = "connecting";
  await meet.command("play");
  assert.equal(meet.status(), "starting");
  meet.peer.connectionState = "connected";
  await delay(150);
  assert.equal(meet.status(), "playing");
  await meet.command("stop");
});

test("rejects foreign messages, unsupported paths and ambiguous microphone senders", async () => {
  const meet = fixture();
  await meet.command("play", {});
  assert.equal(meet.status(), undefined);
  meet.location.pathname = "/";
  await meet.command("play");
  assert.equal(meet.status(), undefined);
  meet.location.pathname = "/abc-defg-hij";
  meet.peer.transceivers.push({ ...meet.peer.transceivers[0] });
  await meet.command("play");
  assert.equal(meet.status(), "idle");
  assert.equal(meet.sender.track, meet.original);
});
