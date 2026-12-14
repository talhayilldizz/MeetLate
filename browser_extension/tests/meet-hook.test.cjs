const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { resolve } = require("node:path");
const { test } = require("node:test");
const { setTimeout: delay } = require("node:timers/promises");
const { runInNewContext } = require("node:vm");

const hook = readFileSync(resolve(__dirname, "../meet-hook.js"), "utf8");

function fixture(microphoneSources, tabMedia = {}) {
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
  class LiveAudio {
    track = new Track("synthetic-device");
    context = Object.assign(new EventTarget(), { resume: async () => {}, state: "running" });
    async prepare() {}
    setInputTracks(tracks) { currentInputs = tracks; }
    start() { this.track.enabled = true; }
    close() {
      this.track.enabled = false;
      this.track.readyState = "ended";
    }
  }

  let currentInputs;

  const location = { origin: "https://meet.google.com", pathname: "/abc-defg-hij" };
  const navigator = {
    userActivation: { isActive: true },
    mediaDevices: { enumerateDevices: async () => [
      { kind: "audioinput", deviceId: "device" },
      { kind: "audiooutput", deviceId: "speaker" },
    ] },
  };
  const messages = [];
  const handlers = new Map();
  const runId = "c56503f9-15cf-45ac-8b9c-b9d2d863a7a8";
  const window = {
    RTCPeerConnection: Peer,
    addEventListener: (type, fn) => handlers.set(type, fn),
    postMessage(message) {
      if (message.channel === "meetlate:status") messages.push(message);
      if (message.type === "prepared") setImmediate(() => dispatch("start"));
    },
  };
  function dispatch(type, source = window, origin = location.origin, fields = {}) {
    handlers.get("message")({
      source, origin,
      data: { channel: "meetlate:command", type, runId, ...fields },
    });
  }
  const context = {
    MeetlateLiveAudio: LiveAudio, MeetlateMicrophoneSources: microphoneSources, RTCRtpSender: Sender, window, location, navigator,
    ...tabMedia,
    AbortController, DOMException, setInterval, clearInterval, setTimeout, clearTimeout,
  };
  runInNewContext(hook, context);
  dispatch("configure", window, location.origin, { url: "chrome-extension://aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/audio/pcm-worklet.js" });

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
    inputTracks: () => currentInputs,
    remoteAudioTracks: () => context.MeetlateRemoteAudioReceivers().map(({ track }) => track),
    status: () => messages.at(-1)?.status,
    async command(type, source = window, origin = location.origin) {
      dispatch(type, source, origin);
      await new Promise(setImmediate);
      await new Promise(setImmediate);
    },
  };
}

test("replaces one mic, stops silently, restores only on an activated command", async () => {
  const meet = fixture();
  await meet.command("prepare");
  assert.equal(meet.status(), "live");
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

test("uses a single active RTP sender and stops if screen sharing begins", async () => {
  let microphone;
  let sharing = false;
  const meet = fixture(undefined, {
    MeetlateActiveMicrophone: () => microphone,
    MeetlateIsSharingDisplay: () => sharing,
  });
  microphone = meet.original;
  const processed = new meet.Track("unknown-device");
  processed.getSettings = () => ({ deviceId: "unknown-device" });
  processed.id = "processed";
  meet.sender.track = processed;
  let active = false;
  meet.sender.getStats = async () => new Map([
    ["source", { trackIdentifier: processed.id }],
    ["outbound", { type: "outbound-rtp", kind: "audio", active, mediaSourceId: "source" }],
  ]);
  await meet.command("prepare");
  await delay(560);
  assert.equal(meet.status(), "starting");
  assert.equal(meet.sender.track, processed);
  active = true;
  await delay(550);
  assert.equal(meet.status(), "live");
  const synthetic = meet.sender.track;
  assert.notEqual(synthetic, processed);
  const refreshed = new meet.Track("unknown-device");
  refreshed.getSettings = () => ({ deviceId: "unknown-device" });
  await meet.sender.replaceTrack(refreshed);
  assert.equal(meet.status(), "live");
  assert.equal(meet.sender.track, synthetic);
  assert.equal(meet.inputTracks()[0], microphone);
  sharing = true;
  await delay(55);
  assert.equal(meet.status(), "silent");
});

test("mute and connection loss both cut the synthetic track", async () => {
  for (const signal of ["mute", "connectionstatechange"]) {
    const meet = fixture();
    await meet.command("prepare");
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
  await meet.command("prepare");
  const synthetic = meet.sender.track;
  const replacement = new meet.Track("different-device");
  await meet.sender.replaceTrack(replacement);
  assert.equal(synthetic.readyState, "ended");
  assert.equal(meet.sender.track, null);
  assert.equal(meet.status(), "silent");
  await meet.command("restore");
  assert.equal(meet.sender.track, replacement);
  await meet.command("prepare");
  assert.equal(meet.status(), "live");
  assert.notEqual(meet.sender.track, replacement);
  await meet.command("stop");
});

test("refreshing the same microphone keeps translation on the existing sender", async () => {
  const meet = fixture();
  await meet.command("prepare");
  const synthetic = meet.sender.track;
  await meet.sender.replaceTrack(synthetic);
  assert.equal(meet.status(), "live");

  const replacement = new meet.Track("device");
  await meet.sender.replaceTrack(replacement);
  assert.equal(meet.status(), "live");
  assert.equal(meet.sender.track, synthetic);
  assert.equal(meet.inputTracks()[0], replacement);

  meet.original.readyState = "ended";
  meet.original.dispatchEvent(new Event("ended"));
  assert.equal(meet.status(), "live");
  replacement.muted = true;
  replacement.dispatchEvent(new Event("mute"));
  assert.equal(meet.status(), "silent");
  assert.equal(synthetic.readyState, "ended");
});

test("returning after Meet detaches a muted microphone leaves the sender muted", async () => {
  const meet = fixture();
  await meet.command("prepare");
  await meet.sender.replaceTrack(null);
  await meet.command("restore");
  assert.equal(meet.sender.track, null);
  assert.equal(meet.status(), "idle");
  await meet.sender.replaceTrack(meet.original);
  await meet.command("prepare");
  assert.equal(meet.status(), "live");
  await meet.command("stop");
});

test("a new connection after rejoining can be used in the same page", async () => {
  const meet = fixture();
  await meet.command("prepare");
  const oldTrack = meet.sender.track;
  meet.peer.connectionState = "closed";
  meet.peer.dispatchEvent(new Event("connectionstatechange"));
  const rejoined = meet.connect();
  await meet.command("restore");
  assert.equal(meet.sender.track, oldTrack);
  assert.equal(oldTrack.readyState, "ended");
  await meet.command("prepare");
  assert.equal(meet.status(), "live");
  assert.notEqual(rejoined.sender.track, rejoined.original);
  await meet.command("stop");
});

test("waits briefly for a negotiating microphone instead of requiring a reload", async () => {
  const meet = fixture();
  meet.peer.connectionState = "connecting";
  await meet.command("prepare");
  assert.equal(meet.status(), "starting");
  meet.peer.connectionState = "connected";
  await delay(150);
  assert.equal(meet.status(), "live");
  await meet.command("stop");
});

test("recognizes a listed microphone without a group ID and ignores an output track", async () => {
  const meet = fixture();
  meet.original.getSettings = () => ({ deviceId: "device" });
  const speaker = new meet.Track("speaker");
  speaker.getSettings = () => ({ deviceId: "speaker" });
  const other = meet.connect();
  other.sender.track = speaker;
  await meet.command("prepare");
  await delay(150);
  assert.equal(meet.status(), "live");
  assert.notEqual(meet.sender.track, meet.original);
  assert.equal(other.sender.track, speaker);
  await meet.command("stop");
  await meet.command("restore");
  assert.equal(meet.sender.track, meet.original);
});

test("switches a verified processed microphone and stops when its physical source mutes", async () => {
  let microphone;
  let processed;
  const meet = fixture((track, isPhysical) => track === processed && isPhysical(microphone) ? [microphone] : []);
  microphone = meet.original;
  processed = new meet.Track(undefined);
  meet.sender.track = processed;
  await meet.command("prepare");
  assert.equal(meet.status(), "live");
  const synthetic = meet.sender.track;
  assert.notEqual(synthetic, processed);
  microphone.muted = true;
  microphone.dispatchEvent(new Event("mute"));
  assert.equal(meet.status(), "silent");
  assert.equal(synthetic.readyState, "ended");
  await meet.command("restore");
  assert.equal(meet.sender.track, processed);
});

test("collects only live negotiated receiver audio, even when a track appears twice", () => {
  const meet = fixture();
  const remote = new meet.Track(undefined);
  const ended = new meet.Track(undefined);
  const video = new meet.Track(undefined);
  const inactive = new meet.Track(undefined);
  ended.readyState = "ended";
  video.kind = "video";
  for (const track of [remote, remote, ended, video]) {
    meet.peer.transceivers.push({ currentDirection: "recvonly", receiver: { track } });
  }
  meet.peer.transceivers.push({ currentDirection: "sendonly", receiver: { track: inactive } });
  const tracks = meet.remoteAudioTracks();
  assert.equal(tracks.length, 1);
  assert.equal(tracks[0], remote);

  meet.peer.connectionState = "closed";
  assert.equal(meet.remoteAudioTracks().length, 0);
  assert.equal(remote.readyState, "live");
});

test("rejects foreign messages, unsupported paths and ambiguous microphone senders", async () => {
  const meet = fixture();
  await meet.command("prepare", {});
  assert.equal(meet.status(), undefined);
  meet.location.pathname = "/";
  await meet.command("prepare");
  assert.equal(meet.status(), undefined);
  meet.location.pathname = "/abc-defg-hij";
  meet.peer.transceivers.push({ ...meet.peer.transceivers[0] });
  await meet.command("prepare");
  assert.equal(meet.status(), "idle");
  assert.equal(meet.sender.track, meet.original);
});
