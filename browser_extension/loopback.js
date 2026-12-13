const play = document.querySelector("#play");
const stop = document.querySelector("#stop");
const file = document.querySelector("#file");
const receiver = document.querySelector("#receiver");
const status = document.querySelector("#status");
let active;

function exampleWav() {
  const rate = 16000;
  const samples = rate * 3;
  const buffer = new ArrayBuffer(44 + samples * 2);
  const view = new DataView(buffer);
  view.setUint32(0, 0x52494646); // RIFF
  view.setUint32(4, buffer.byteLength - 8, true);
  view.setUint32(8, 0x57415645); // WAVE
  view.setUint32(12, 0x666d7420); // fmt
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); // PCM
  view.setUint16(22, 1, true);
  view.setUint32(24, rate, true);
  view.setUint32(28, rate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  view.setUint32(36, 0x64617461); // data
  view.setUint32(40, samples * 2, true);
  for (let index = 0; index < samples; index++) {
    const time = index / rate;
    const envelope = Math.min(1, time * 40, (3 - time) * 40);
    view.setInt16(44 + index * 2, 4000 * envelope * Math.sin(2 * Math.PI * 440 * time), true);
  }
  return buffer;
}

function waitFor(target, event, check, signal) {
  signal.throwIfAborted();
  if (check()) return Promise.resolve();
  return new Promise((resolve, reject) => {
    function cleanup() {
      target.removeEventListener(event, onChange);
      signal.removeEventListener("abort", onAbort);
    }
    function onChange() {
      if (!check()) return;
      cleanup();
      resolve();
    }
    function onAbort() {
      cleanup();
      reject(signal.reason);
    }
    target.addEventListener(event, onChange);
    signal.addEventListener("abort", onAbort);
  });
}

function finish(run, message) {
  if (!run || active !== run) return;
  active = undefined;
  run.controller.abort();
  run.route?.close();
  run.initialTrack?.stop();
  run.senderPeer?.close();
  run.receiverPeer?.close();
  receiver.srcObject = null;
  status.textContent = message;
  play.disabled = file.disabled = false;
  stop.disabled = true;
}

play.addEventListener("click", async () => {
  if (active) return;
  const run = { controller: new AbortController() };
  active = run;
  const signal = AbortSignal.any([run.controller.signal, AbortSignal.timeout(8000)]);
  play.disabled = file.disabled = true;
  stop.disabled = false;
  status.textContent = "Yerel WebRTC bağlantısı hazırlanıyor…";
  try {
    run.route = new MeetlateWav.WavRoute();
    const context = run.route.context;
    const initial = context.createMediaStreamDestination();
    run.initialTrack = initial.stream.getAudioTracks()[0];
    const resumed = context.resume();
    // Attach a rejection handler immediately; reading a selected file is asynchronous.
    const ready = Promise.all([
      resumed,
      (file.files[0] ? MeetlateWav.readWav(file.files[0]) : Promise.resolve(exampleWav()))
        .then((bytes) => run.route.prepare(bytes)),
      waitFor(context, "statechange", () => context.state === "running", signal),
    ]);
    await ready;
    signal.throwIfAborted();
    const senderPeer = run.senderPeer = new RTCPeerConnection();
    const receiverPeer = run.receiverPeer = new RTCPeerConnection();
    const sender = senderPeer.addTrack(run.initialTrack, initial.stream);
    receiverPeer.addEventListener("track", ({ track }) => {
      receiver.srcObject = new MediaStream([track]);
    }, { once: true });
    await senderPeer.setLocalDescription(await senderPeer.createOffer());
    await waitFor(senderPeer, "icegatheringstatechange", () => senderPeer.iceGatheringState === "complete", signal);
    await receiverPeer.setRemoteDescription(senderPeer.localDescription);
    await receiverPeer.setLocalDescription(await receiverPeer.createAnswer());
    await waitFor(receiverPeer, "icegatheringstatechange", () => receiverPeer.iceGatheringState === "complete", signal);
    await senderPeer.setRemoteDescription(receiverPeer.localDescription);
    await waitFor(senderPeer, "connectionstatechange", () => senderPeer.connectionState === "connected", signal);
    await receiver.play();
    signal.throwIfAborted();
    await sender.replaceTrack(run.route.track);
    if (active !== run) return;
    run.route.play(() => finish(run, "Demo tamamlandı."));
    status.textContent = "WAV yerel WebRTC alıcısında oynatılıyor.";
  } catch (error) {
    const message = error.name === "TimeoutError" ? "Yerel WebRTC bağlantısı zaman aşımına uğradı." : error.message;
    finish(run, message);
  }
});

stop.addEventListener("click", () => finish(active, "Demo durduruldu."));
window.addEventListener("pagehide", () => { if (active) finish(active, "Demo durduruldu."); });
