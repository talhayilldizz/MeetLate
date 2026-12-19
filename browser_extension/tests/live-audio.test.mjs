import assert from "node:assert/strict";
import { test } from "node:test";
import { setImmediate as tick } from "node:timers/promises";
import "../audio/live-audio.js";

class AudioContextMock {
  destination = {};
  decoding = new Map();
  started = [];
  current = null;
  track = { enabled: true, stop() { this.stopped = true; } };

  createMediaStreamDestination() {
    return { stream: { getAudioTracks: () => [this.track] } };
  }

  decodeAudioData(wav) {
    return new Promise((resolve, reject) => this.decoding.set(wav, { resolve, reject }));
  }

  createBufferSource() {
    const context = this;
    return {
      connect(destination) { this.destination = destination; },
      disconnect() { this.disconnected = true; },
      start() {
        assert.equal(context.current, null, "WAV playback must never overlap");
        context.current = this;
        context.started.push(this.buffer);
      },
      stop() { assert.equal(context.current, this); context.current = null; },
      end() { assert.equal(context.current, this); context.current = null; this.onended(); },
    };
  }

  async close() { this.closed = true; }
}

globalThis.AudioContext = AudioContextMock;

test("both playback destinations predecode one chunk and play a bounded FIFO without overlap", async () => {
  for (const output of ["local", "meeting"]) {
    const route = new globalThis.MeetlateLiveAudio(output);
    const { context } = route;
    const played = [];
    for (let part = 1; part <= 6; part++) {
      assert.equal(route.enqueue(part, () => played.push(part), assert.fail), true);
    }
    assert.equal(route.enqueue(7, assert.fail, assert.fail), false);
    assert.deepEqual([...context.decoding.keys()], [1, 2]);

    // The second decode may finish before the first one. Playback must still be FIFO.
    context.decoding.get(2).resolve(2);
    await tick();
    assert.deepEqual(context.started, []);
    context.decoding.get(1).resolve(1);
    await tick();
    assert.deepEqual(context.started, [1]);
    assert.equal(context.current.destination, route.destination);

    for (let part = 1; part <= 6; part++) {
      context.current.end();
      await tick();
      assert.deepEqual(played, Array.from({ length: part }, (_, index) => index + 1));
      if (part < 5) {
        assert.ok(context.decoding.has(part + 2));
        context.decoding.get(part + 2).resolve(part + 2);
      }
    }
    assert.deepEqual(context.started, [1, 2, 3, 4, 5, 6]);
    assert.equal(context.current, null);
    assert.equal(route.queue.length, 0);
    route.close();
    assert.equal(context.closed, true);
  }
});

test("closing during playback or decode clears pending audio and ignores late callbacks", async () => {
  for (const playing of [true, false]) {
    const route = new globalThis.MeetlateLiveAudio("meeting");
    const { context } = route;
    route.enqueue(1, assert.fail, assert.fail);
    route.enqueue(2, assert.fail, assert.fail);
    let lateEnded;
    if (playing) {
      context.decoding.get(1).resolve(1);
      await tick();
      lateEnded = context.current.onended;
    }
    route.close();
    lateEnded?.();
    context.decoding.get(1).resolve(1);
    context.decoding.get(2).resolve(2);
    await tick();
    assert.deepEqual(context.started, playing ? [1] : []);
    assert.equal(context.current, null);
    assert.equal(route.queue.length, 0);
    assert.equal(context.track.stopped, true);
    assert.equal(route.enqueue(3, assert.fail, assert.fail), false);
  }
});

test("a prefetched decode failure is reported once at its FIFO position", async () => {
  const route = new globalThis.MeetlateLiveAudio("local");
  const { context } = route;
  const played = [];
  const failures = [];
  route.enqueue(1, () => played.push(1), assert.fail);
  route.enqueue(2, assert.fail, (message) => { failures.push(message); route.close(); });
  route.enqueue(3, assert.fail, assert.fail);
  context.decoding.get(2).reject(new Error("invalid WAV"));
  context.decoding.get(1).resolve(1);
  await tick();
  assert.deepEqual(failures, []);
  context.current.end();
  await tick();
  assert.deepEqual(played, [1]);
  assert.deepEqual(failures, ["Çevirinin WAV sesi açılamadı."]);
  assert.deepEqual(context.started, [1]);
  assert.equal(route.queue.length, 0);
});
