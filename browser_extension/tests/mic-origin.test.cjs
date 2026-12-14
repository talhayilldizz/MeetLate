const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { runInNewContext } = require("node:vm");
const { test } = require("node:test");

test("traces processed tracks and matches only microphone devices actually opened by Meet", async () => {
  class Track {
    kind = "audio";
    readyState = "live";
    constructor(deviceId) { this.deviceId = deviceId; }
    getSettings() { return { deviceId: this.deviceId }; }
    clone() { return new Track(this.deviceId); }
  }
  class Node {
    connect(target) { return target; }
    disconnect() {}
  }
  class Context {
    createMediaStreamSource() { return new Node(); }
    createMediaStreamDestination() {
      const node = new Node();
      const track = new Track();
      node.stream = { getAudioTracks: () => [track] };
      return node;
    }
  }
  class Source extends Node {}
  class Destination extends Node {
    track = new Track();
    stream = { getAudioTracks: () => [this.track] };
  }
  const globals = { AudioContext: Context, AudioNode: Node, MediaStreamTrack: Track,
    MediaStreamAudioSourceNode: Source, MediaStreamAudioDestinationNode: Destination,
    navigator: { mediaDevices: { async getUserMedia(constraints) {
      const track = new Track(constraints.audio.deviceId);
      return { getAudioTracks: () => [track] };
    } } },
  };
  runInNewContext(readFileSync(require.resolve("../audio/mic-origin.js"), "utf8"), globals);
  const graph = new Context();
  const microphone = new Track();
  const other = new Track();
  const micInput = graph.createMediaStreamSource({ getAudioTracks: () => [microphone] });
  const otherInput = graph.createMediaStreamSource({ getAudioTracks: () => [other] });
  const processing = new Node();
  const output = graph.createMediaStreamDestination();
  assert.equal(micInput.connect(processing).connect(output), output);
  const track = output.stream.getAudioTracks()[0];
  const sources = (candidate = track) => globals.MeetlateMicrophoneSources(candidate, (source) => source === microphone);
  assert.equal(sources()[0], microphone);
  assert.equal(sources(track.clone())[0], microphone);
  otherInput.connect(processing);
  assert.equal(sources().length, 0);
  otherInput.disconnect(processing, 0, 0);
  assert.equal(sources().length, 0);
  otherInput.disconnect(processing);
  assert.equal(sources()[0], microphone);
  micInput.disconnect();
  assert.equal(sources().length, 0);

  const constructedInput = new globals.MediaStreamAudioSourceNode(graph, { mediaStream: { getAudioTracks: () => [microphone] } });
  const constructedOutput = new globals.MediaStreamAudioDestinationNode(graph);
  constructedInput.connect(constructedOutput);
  assert.equal(sources(constructedOutput.track)[0], microphone);

  const real = (await globals.navigator.mediaDevices.getUserMedia({ audio: { deviceId: "mic" } })).getAudioTracks()[0];
  const display = (await globals.navigator.mediaDevices.getUserMedia({
    audio: { deviceId: "display", mandatory: { chromeMediaSource: "desktop" } },
  })).getAudioTracks()[0];
  assert.equal(sources(new Track("mic"))[0], real);
  assert.equal(sources(real.clone())[0], real);
  assert.equal(sources(display).length, 0);
  real.readyState = "ended";
  assert.equal(sources(new Track("mic")).length, 0);
});
