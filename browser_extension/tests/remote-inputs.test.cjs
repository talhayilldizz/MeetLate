const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { resolve } = require("node:path");
const { test } = require("node:test");
const { runInNewContext } = require("node:vm");

const script = readFileSync(resolve(__dirname, "../audio/remote-inputs.js"), "utf8");

test("matches Meet playback by track identity and only primes silent unmatched receivers", async () => {
  const heard = { id: "heard", muted: false, enabled: true };
  const silent = { id: "silent", muted: false, enabled: true };
  const unrelated = { id: "local", muted: false, enabled: true };
  const muted = { id: "muted", muted: true, enabled: true };
  const players = [];
  let time = 0;
  let rtpDuration = 1;
  let rtpEnergy = 0;
  let sourceTracks;
  const route = {
    setInputTracks(tracks) { sourceTracks = [...tracks]; },
    inputPeak(track) { return track === heard ? 0.3 : 0; },
  };
  const context = {
    performance: { now: () => time },
    document: {
      querySelectorAll: () => [
        { paused: false, muted: false, volume: 0.5, srcObject: { getAudioTracks: () => [heard, unrelated] } },
        { paused: false, muted: true, volume: 1, srcObject: { getAudioTracks: () => [silent] } },
      ],
    },
    MediaStream: class { constructor(tracks) { this.tracks = tracks; } },
    Audio: class {
      constructor() { players.push(this); }
      async play() {
        assert.equal(this.muted, true);
        assert.equal(this.volume, 0);
        this.paused = false;
      }
      pause() { this.paused = true; }
    },
  };
  runInNewContext(script, context);
  const receiver = (track) => ({
    track,
    async getStats() {
      return new Map([["receiver", {
        id: track.id, kind: "audio", type: "inbound-rtp", trackIdentifier: track.id,
        packetsReceived: 100, audioLevel: 0,
        totalSamplesDuration: rtpDuration, totalAudioEnergy: track === heard ? rtpEnergy : 0,
      }]]);
    },
  });
  const receivers = [receiver(heard), receiver(silent), receiver(muted)];
  const inputs = new context.MeetlateRemoteInputs();
  inputs.update(receivers, route);
  assert.deepEqual(sourceTracks, [heard, silent, muted]);
  assert.equal(players.length, 0);
  await inputs.snapshot();

  time = 500;
  rtpDuration = 2;
  rtpEnergy = 0.25;
  inputs.update(receivers, route);
  assert.equal(players.length, 1);
  assert.equal(players[0].srcObject.tracks[0], silent);
  const measured = await inputs.snapshot();
  assert.equal(measured[0].matched, true);
  assert.equal(measured[0].sourcePeak, 0.3);
  assert.equal(measured[0].rtpPeak, 0.5);
  assert.equal(measured[1].matched, false);
  assert.equal(measured[1].player, "playing");
  assert.equal(measured[2].player, "none");

  inputs.update([receivers[0]], route);
  assert.equal(players[0].paused, true);
  assert.equal(players[0].srcObject, null);
});
