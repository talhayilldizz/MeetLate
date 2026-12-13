import assert from "node:assert/strict";
import { test } from "node:test";
import "../audio/pcm.js";
import "../audio/pcm-meter.js";
import { StreamProtocol } from "../transport/stream-protocol.mjs";

const { decode, encode } = globalThis.MeetlateAudioPayload;

function pcm(inputRate, samples, blockSize) {
  const frames = [];
  const encoder = new globalThis.MeetlatePcm(inputRate, (frame) => frames.push(frame));
  for (let index = 0; index < samples.length; index += blockSize) {
    encoder.write(samples.subarray(index, index + blockSize));
  }
  return frames;
}

function asSamples(frames) {
  return frames.flatMap((frame) => {
    assert.equal(frame.byteLength, 1024);
    const view = new DataView(frame);
    return Array.from({ length: 512 }, (_, index) => view.getInt16(index * 2, true));
  });
}

function tone(rate, frequency) {
  return Float32Array.from({ length: rate }, (_, index) => 0.7 * Math.sin(2 * Math.PI * frequency * index / rate));
}

function rms(samples) {
  return Math.sqrt(samples.reduce((sum, sample) => sum + sample ** 2, 0) / samples.length);
}

test("resampling preserves the stream phase across render blocks at 44.1 and 48 kHz", () => {
  for (const rate of [44100, 48000]) {
    const input = tone(rate, 1000);
    const frames = pcm(rate, input, 128);
    assert.equal(frames.length, Math.floor(16000 / 512));
    assert.deepEqual(frames, pcm(rate, input, rate));
    assert.ok(rms(asSamples(frames).slice(512)) > 15000);
  }
});

test("filters above 8 kHz, preserves silence and saturates signed little-endian PCM", () => {
  assert.ok(rms(asSamples(pcm(48000, tone(48000, 12000), 128)).slice(512)) < 400);
  assert.ok(asSamples(pcm(48000, new Float32Array(1536), 128)).every((sample) => sample === 0));
  for (const [value, expected] of [[1.5, 32767], [-1.5, -32768]]) {
    const frames = pcm(48000, new Float32Array(1536).fill(value), 128);
    assert.equal(new DataView(frames[0]).getInt16(1022, true), expected);
  }
});

const sessionId = 27;
const ready = JSON.stringify({
  type: "stream_ready", session_id: sessionId, direction: "outgoing",
  sample_rate: 16000, channels: 1, frame_bytes: 1024,
});
const audio = Buffer.alloc(44);
audio.write("RIFF", 0);
audio.write("WAVE", 8);
const wav = Uint8Array.from(audio).buffer;
const translated = {
  type: "translation_completed", session_id: sessionId, direction: "outgoing",
  audio_size: wav.byteLength, audio_format: "wav",
};

test("waits for matching stream_ready and pairs translation JSON with the following WAV", () => {
  const protocol = new StreamProtocol(sessionId);
  assert.throws(() => protocol.read(JSON.stringify(translated)), /PCM/);
  assert.deepEqual(protocol.read(ready), { type: "stream_ready" });
  assert.deepEqual(protocol.read(JSON.stringify(translated)), { type: "translation_completed" });
  assert.deepEqual(protocol.read(wav), { type: "wav", buffer: wav });
  assert.deepEqual(protocol.read(JSON.stringify({ type: "queue_full" })), { type: "queue_full" });
  assert.deepEqual(protocol.read(JSON.stringify({ type: "stream_end" })), { type: "stream_end" });
});

test("rejects mismatched, unpaired, oversize or malformed WAV payloads", () => {
  const protocol = new StreamProtocol(sessionId);
  protocol.read(ready);
  assert.throws(() => protocol.read(wav), /beklenmeyen/);
  assert.throws(() => protocol.read(JSON.stringify({ ...translated, session_id: 28 })), /eşleşmiyor/);
  assert.throws(() => protocol.read(JSON.stringify({ ...translated, audio_size: 8 * 1024 * 1024 })), /geçersiz/);
  protocol.read(JSON.stringify(translated));
  assert.throws(() => protocol.read(JSON.stringify({ type: "speech_end" })), /boyutta/);
  assert.throws(() => protocol.read(wav.slice(0, -1)), /boyutta/);
  assert.deepEqual(decode(encode(wav), 44), wav);
  assert.equal(decode(encode(wav), 43), null);
  assert.equal(decode("%%%", 44), null);
});

test("incoming validates its own direction and rejects outgoing WAV metadata", () => {
  const protocol = new StreamProtocol(sessionId, "incoming");
  assert.throws(() => protocol.read(ready), /PCM/);
  const reverseReady = { ...JSON.parse(ready), direction: "incoming" };
  assert.deepEqual(protocol.read(JSON.stringify(reverseReady)), { type: "stream_ready" });
  assert.throws(() => protocol.read(JSON.stringify(translated)), /eşleşmiyor/);
  protocol.read(JSON.stringify({ ...translated, direction: "incoming" }));
  assert.deepEqual(protocol.read(wav), { type: "wav", buffer: wav });
});
test("incoming diagnostics distinguish absent frames, silence and signed PCM signal", () => {
  const meter = new globalThis.MeetlatePcmMeter();
  assert.deepEqual(meter.takeWindow(), { windowFrames: 0, rms: null, peak: null, maxPeak: null });

  const silence = new ArrayBuffer(1024);
  meter.add(silence);
  assert.deepEqual(meter.takeWindow(), { windowFrames: 1, rms: null, peak: null, maxPeak: null });

  const samples = new DataView(new ArrayBuffer(1024));
  for (let index = 0; index < 512; index++) {
    samples.setInt16(index * 2, index % 2 ? 16384 : -16384, true);
  }
  meter.add(samples.buffer);
  meter.add(silence);
  const level = meter.takeWindow();
  assert.equal(meter.frames, 3);
  assert.equal(level.windowFrames, 2);
  assert.ok(Math.abs(level.peak - -6.0206) < 0.001);
  assert.ok(Math.abs(level.rms - -9.0309) < 0.001);
  assert.equal(meter.takeWindow().maxPeak, level.peak);
  meter.add(new ArrayBuffer(2));
  assert.equal(meter.frames, 3);
});
