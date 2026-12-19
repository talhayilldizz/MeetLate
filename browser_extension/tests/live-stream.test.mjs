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
  assert.deepEqual(protocol.read(JSON.stringify(translated)), translated);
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

function earlyProtocol(direction = "outgoing") {
  const protocol = new StreamProtocol(sessionId, direction);
  const event = { ...JSON.parse(ready), direction, early_tts: true };
  assert.deepEqual(protocol.read(JSON.stringify(event)), { type: "stream_ready", early_tts: true });
  return protocol;
}

const chunk = { ...translated, type: "translation_audio_chunk", segment_id: "segment-a", chunk_index: 1 };

test("pairs Early TTS chunks immediately and returns metadata-only completion in both directions", () => {
  for (const direction of ["incoming", "outgoing"]) {
    const protocol = earlyProtocol(direction);
    const metadata = { ...chunk, direction };
    for (const chunk_index of [1, 2, 3]) {
      const event = { ...metadata, chunk_index };
      assert.deepEqual(protocol.read(JSON.stringify(event)), event);
      assert.deepEqual(protocol.read(wav), { type: "wav", buffer: wav, segmentId: "segment-a", chunkIndex: chunk_index });
    }
    const result = { type: "translation_completed", session_id: sessionId, direction,
      segment_id: "segment-a", audio_count: 3, original_text: "Merhaba", translated_text: "Hello", transcript_id: 7 };
    assert.deepEqual(protocol.read(JSON.stringify(result)), result);
    assert.throws(() => protocol.read(wav), /beklenmeyen/);
    assert.throws(() => protocol.read(JSON.stringify(metadata)), /eşleşmiyor/);
    assert.throws(() => protocol.read(JSON.stringify(result)), /eşleşmiyor/);
    assert.deepEqual(protocol.read(JSON.stringify({ ...metadata, segment_id: "segment-b" })).chunk_index, 1);
    assert.equal(protocol.read(wav).segmentId, "segment-b");
  }
});

test("validates Early TTS chunk metadata, binary pairing and sequence", () => {
  for (const fields of [
    { session_id: 99 }, { direction: "incoming" }, { segment_id: null }, { segment_id: " " },
    { segment_id: "x".repeat(129) }, { chunk_index: 0 }, { chunk_index: -1 }, { chunk_index: 1.1 },
    { chunk_index: "1" }, { chunk_index: 2 }, { audio_size: undefined }, { audio_size: 43 },
    { audio_size: 4 * 1024 * 1024 + 1 }, { audio_format: "mp3" }, { audio_format: undefined },
  ]) {
    assert.throws(() => earlyProtocol().read(JSON.stringify({ ...chunk, ...fields })), /geçersiz|eşleşmiyor/);
  }
  const protocol = earlyProtocol();
  protocol.read(JSON.stringify(chunk));
  assert.throws(() => protocol.read(JSON.stringify({ type: "speech_end" })), /boyutta/);
  assert.throws(() => protocol.read(wav.slice(0, -1)), /boyutta/);
  assert.throws(() => protocol.read(new ArrayBuffer(44)), /boyutta/);
  protocol.read(wav);
  for (const fields of [{ chunk_index: 1 }, { chunk_index: 3 }, { segment_id: "segment-b", chunk_index: 1 }]) {
    assert.throws(() => protocol.read(JSON.stringify({ ...chunk, ...fields })), /eşleşmiyor/);
  }
  protocol.read(JSON.stringify({ ...chunk, chunk_index: 2 }));
  protocol.read(wav);
  assert.throws(() => protocol.read(JSON.stringify({ ...translated, segment_id: "segment-a" })), /beklenmeyen WAV/);
});

test("partial translation failure ends only its segment and does not permit its audio to replay", () => {
  const protocol = earlyProtocol();
  protocol.read(JSON.stringify(chunk));
  protocol.read(wav);
  const failure = { type: "translation_failed", direction: "outgoing", segment_id: "segment-a", audio_count: 1, partial_audio: true };
  assert.throws(() => protocol.read(JSON.stringify({ ...failure, audio_count: 2 })), /eşleşmiyor/);
  assert.deepEqual(protocol.read(JSON.stringify(failure)), failure);
  assert.throws(() => protocol.read(JSON.stringify(chunk)), /eşleşmiyor/);
  assert.throws(() => protocol.read(JSON.stringify(failure)), /eşleşmiyor/);
  const emptyFailure = { ...failure, segment_id: "segment-b", audio_count: 0, partial_audio: false };
  assert.deepEqual(protocol.read(JSON.stringify(emptyFailure)), emptyFailure);
  assert.throws(() => protocol.read(JSON.stringify({ ...chunk, segment_id: "segment-b" })), /eşleşmiyor/);
  protocol.read(JSON.stringify({ ...chunk, segment_id: "segment-c" }));
  assert.equal(protocol.read(wav).segmentId, "segment-c");
});

test("legacy completion may contain metadata only and old failures can omit segment identifiers", () => {
  const protocol = new StreamProtocol(sessionId);
  protocol.read(ready);
  const result = { type: "translation_completed", session_id: sessionId, direction: "outgoing", transcript_id: null };
  assert.deepEqual(protocol.read(JSON.stringify(result)), result);
  assert.deepEqual(protocol.read(JSON.stringify({ type: "translation_failed" })), { type: "translation_failed" });
  assert.deepEqual(protocol.read(JSON.stringify(translated)), translated);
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
