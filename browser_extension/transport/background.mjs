import { StreamProtocol } from "./stream-protocol.mjs";

const { frameBytes, encode, decode } = globalThis.MeetlateAudioPayload;
const backend = "http://127.0.0.1:8000";
const meetRoom = /^https:\/\/meet\.google\.com\/[a-z]{3}-[a-z]{4}-[a-z]{3}\/?(?:[?#]|$)/;
const playerCapacity = 3;
const waitingAudioCapacity = 5;
let activeMeeting;
let openingAudioDocument;

async function prepareTabAudio(run) {
  const path = "tab-audio.html";
  const url = chrome.runtime.getURL(path);
  openingAudioDocument ??= (async () => {
    const contexts = await chrome.runtime.getContexts({ contextTypes: ["OFFSCREEN_DOCUMENT"], documentUrls: [url] });
    if (!contexts.length) {
      await chrome.offscreen.createDocument({
        url: path, reasons: ["USER_MEDIA"], justification: "İzin verilen Meet sekmesinin sesini çevirip cihazda oynatmak.",
      });
    }
  })().finally(() => { openingAudioDocument = undefined; });
  await openingAudioDocument;
  if (run.phase === "closed") return;

  let streamId;
  try {
    streamId = await chrome.tabCapture.getMediaStreamId({ targetTabId: run.meeting.tabId });
  } catch {
    throw new Error("Meet sekmesinin sesi açılamadı. Meetlate simgesinden paneli yeniden aç ve tekrar başlat.");
  }
  if (run.phase === "closed") return;
  run.captureToken = crypto.randomUUID();
  const result = await chrome.runtime.sendMessage({
    type: "meetlate:prepare-tab-audio", streamId, token: run.captureToken,
  });
  if (run.phase !== "closed" && (result?.ready !== true || !run.capturePort)) {
    throw new Error(result?.error || "Meet sekmesinin ses yakalaması başlatılamadı.");
  }
}

function request(path, options) {
  return fetch(backend + path, {
    ...options,
    credentials: "omit",
    redirect: "error",
    cache: "no-store",
    signal: AbortSignal.timeout(7000),
  });
}

function send(run, message) {
  if (!run.connected) return;
  try {
    run.port.postMessage(message);
  } catch {
    run.connected = false;
    finish(run);
  }
}

async function cleanup(run) {
  const { meeting } = run;
  let message = run.endMessage;
  meeting.runs.delete(run.direction);
  if (meeting.runs.size === 0) {
    meeting.closing = true;
    try {
      if (meeting.ownsSession) {
        const response = await request(`/api/sessions/${meeting.sessionId}/stop`, { method: "POST" });
        if (!response.ok && response.status !== 409) throw new Error();
      }
    } catch {
      message += " Yerel oturum kapatılamadı. Backend’de aktif oturumu kontrol et.";
    }
    activeMeeting = undefined;
  }
  send(run, { type: "ended", message });
}

function finish(run, message = "Canlı çeviri durduruldu.") {
  if (run.phase === "closed") return;
  run.phase = "closed";
  run.endMessage = message;
  run.waitingWav.length = 0;
  clearTimeout(run.deadline);
  clearInterval(run.watchdog);
  run.socket?.close();
  run.capturePort?.disconnect();
  send(run, { type: "halt", message });
  // A start request that was already submitted can still have created a session.
  // Keep its response long enough to close that specific session.
  if (!run.starting) void cleanup(run);
}

function drain(run) {
  if (run.phase === "draining" || run.phase === "closed") return;
  if (run.phase !== "ready" || run.socket.readyState !== WebSocket.OPEN) {
    finish(run);
    return;
  }
  run.phase = "draining";
  run.waitingWav.length = 0;
  clearInterval(run.watchdog);
  run.capturePort?.disconnect();
  run.socket.send("stop");
  run.deadline = setTimeout(() => finish(run), 10000);
}

function relayBackend(run, data) {
  if (run.phase === "closed") return;
  try {
    const event = run.protocol.read(data);
    switch (event.type) {
      case "stream_ready":
        clearTimeout(run.deadline);
        run.phase = "ready";
        run.lastFrame = performance.now();
        run.frameCredit = 12;
        run.watchdog = setInterval(() => {
          if (performance.now() - run.lastFrame > 6000) finish(run, "Ses akışı kesildi. Çeviri durduruldu.");
        }, 1000);
        run.capturePort?.postMessage({ type: "ready" });
        send(run, { type: "ready" });
        break;
      case "speech_start":
      case "speech_end":
      case "speech_discarded":
      case "translation_failed":
      case "queue_full":
        if (run.phase === "ready") send(run, { type: event.type });
        break;
      case "translation_completed":
        if (run.phase === "ready" && run.direction === "incoming") send(run, { type: event.type });
        break;
      case "wav":
        if (run.phase !== "ready") break;
        if (run.pendingWav < playerCapacity) {
          deliverWav(run, event.buffer);
        } else if (run.waitingWav.length < waitingAudioCapacity) {
          run.waitingWav.push(event.buffer);
        } else {
          send(run, { type: "playback_queue_full" });
        }
        break;
      case "error":
        finish(run, "Yerel backend ses akışını reddetti.");
        break;
      case "stream_end":
        finish(run, run.phase === "draining" ? undefined : "Yerel ses oturumu sona erdi.");
        break;
    }
  } catch (error) {
    finish(run, error instanceof SyntaxError ? "Backend geçersiz JSON gönderdi." : error.message);
  }
}

function deliverWav(run, buffer) {
  const message = { type: "wav", audio: encode(buffer) };
  run.pendingWav++;
  if (run.capturePort) run.capturePort.postMessage(message);
  else send(run, message);
}

function acknowledgePlayback(run, type) {
  if ((type !== "played" && type !== "playback_dropped") || !run.pendingWav) return;
  run.pendingWav--;
  if (run.phase !== "ready") return;
  if (type === "playback_dropped") send(run, { type: "playback_queue_full" });
  if (run.waitingWav.length) deliverWav(run, run.waitingWav.shift());
}

function openSocket(run) {
  const { sessionId } = run.meeting;
  const socket = new WebSocket(`ws://127.0.0.1:8000/api/streaming/${sessionId}/${run.direction}`);
  run.socket = socket;
  run.protocol = new StreamProtocol(sessionId, run.direction);
  socket.binaryType = "arraybuffer";
  socket.addEventListener("message", ({ data }) => relayBackend(run, data));
  socket.addEventListener("close", ({ code }) => {
    const messages = {
      1008: "Yerel oturum geçersiz veya bu ses yönü zaten kullanımda.",
      1013: "Yerel modeller bu oturum için hazır değil.",
      1011: "Yerel backend ses akışında hata verdi.",
    };
    finish(run, messages[code] ?? "Yerel ses bağlantısı kapandı.");
  });
  run.deadline = setTimeout(() => finish(run, "Yerel ses bağlantısı zaman aşımına uğradı."), 7000);
}

async function openSession(meeting) {
  const { source, saveTranscript } = meeting;
  const target = source === "tr" ? "en" : "tr";
  const health = await request("/api/models/status");
  if (!health.ok) throw new Error("Yerel model durumu okunamadı.");
  const { status } = await health.json();
  if ([...meeting.runs.values()].every((run) => run.phase === "closed")) return;
  if (status !== "ready") throw new Error("Yerel modeller hazır değil. Backend durumunu kontrol et.");
  const response = await request("/api/sessions/start", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      title: "Meetlate – Google Meet",
      source_language: source,
      target_language: target,
      save_transcript: saveTranscript,
      generate_report: 0,
    }),
  });
  if (response.status === 409) {
    const current = await request("/api/sessions/active");
    const active = current.ok ? await current.json() : null;
    if (!Number.isSafeInteger(active?.id) || active.id < 1 || active.status !== "active" ||
        active.source_language !== source || active.target_language !== target ||
        active.save_transcript !== saveTranscript) {
      throw new Error("Yerel backend’de başka bir oturum açık. Dil ve kayıt ayarlarını kontrol et.");
    }
    meeting.sessionId = active.id;
  } else if (response.ok) {
    const session = await response.json();
    if (!Number.isSafeInteger(session.id) || session.id < 1) throw new Error("Yerel oturum kimliği geçersiz.");
    meeting.sessionId = session.id;
    meeting.ownsSession = true;
    if (session.save_transcript !== saveTranscript) {
      throw new Error("Yerel oturumun kayıt ayarı seçiminle uyuşmuyor.");
    }
  } else if (response.status === 503) {
    throw new Error("Yerel modeller seçilen dil yönü için hazır değil.");
  } else {
    throw new Error("Yerel çeviri oturumu başlatılamadı.");
  }
}

async function start(run) {
  try {
    if (run.direction === "incoming") await Promise.all([run.meeting.opening, prepareTabAudio(run)]);
    else await run.meeting.opening;
    if (run.phase === "closed") return;
    if (!run.meeting.sessionId) throw new Error("Yerel Meetlate oturumu henüz açılmadı.");
    openSocket(run);
  } catch (error) {
    finish(run, ["TypeError", "TimeoutError"].includes(error.name)
      ? "127.0.0.1:8000 adresindeki Meetlate backend’ine ulaşılamadı."
      : error.message);
  } finally {
    if (run.phase === "closed") await run.meeting.opening.catch(() => {});
    run.starting = false;
    if (run.phase === "closed") void cleanup(run);
  }
}

function acceptFrame(run, audio) {
  if (run.phase !== "ready") return;
  const now = performance.now();
  // Leave margin for render batching and clock differences at ~31 PCM frames/s.
  run.frameCredit = Math.min(12, run.frameCredit + (now - run.lastFrame) / 29);
  if (run.frameCredit < 1) {
    finish(run, "Ses kareleri beklenenden hızlı geliyor. Çeviri durduruldu.");
    return;
  }
  const frame = decode(audio, frameBytes);
  if (!frame || frame.byteLength !== frameBytes) {
    finish(run, "Ses verisi beklenen PCM biçiminde değil.");
    return;
  }
  if (run.socket.readyState !== WebSocket.OPEN || run.socket.bufferedAmount >= 16 * frameBytes) {
    finish(run, "Yerel ses bağlantısının gönderim kuyruğu doldu veya bağlantı koptu.");
    return;
  }
  run.socket.send(frame);
  run.frameCredit--;
  run.lastFrame = now;
  if (run.capturePort) run.capturePort.postMessage({ type: "ack" });
  else send(run, { type: "ack" });
}

function connectTabAudio(port) {
  if (port.sender?.id !== chrome.runtime.id || port.sender.url !== chrome.runtime.getURL("tab-audio.html") ||
      port.sender.tab) return;
  let run;
  port.onMessage.addListener((message) => {
    if (!run) {
      const pending = activeMeeting?.runs.get("incoming");
      if (message?.type !== "attach" || !pending?.captureToken || message.token !== pending.captureToken ||
          pending.phase !== "starting" || pending.capturePort) {
        port.disconnect();
        return;
      }
      run = pending;
      run.capturePort = port;
      run.captureToken = undefined;
      return;
    }
    if (run.phase === "closed") return;
    try {
      if (message?.type === "pcm") acceptFrame(run, message.audio);
      acknowledgePlayback(run, message?.type);
      if (message?.type === "error") finish(run, "Meet sekmesinden gelen ses durdu. Çeviriyi yeniden başlat.");
    } catch {
      finish(run, "Yerel ses bağlantısı kesildi. Çeviriyi yeniden başlat.");
    }
  });
  port.onDisconnect.addListener(() => {
    if (run && run.phase !== "draining") finish(run, "Meet sekmesinin ses yakalaması kapandı.");
  });
}

chrome.runtime.onConnect.addListener((port) => {
  if (port.name === "meetlate:tab-audio") {
    connectTabAudio(port);
    return;
  }
  const { sender } = port;
  const tabId = sender?.tab?.id;
  if (!["meetlate:outgoing", "meetlate:incoming"].includes(port.name) || sender?.id !== chrome.runtime.id ||
      sender.frameId !== 0 || !Number.isInteger(tabId) || !meetRoom.test(sender.url ?? "")) return;
  const direction = port.name.slice("meetlate:".length);
  const room = new URL(sender.url).pathname.replace(/\/$/, "");
  let run;
  port.onMessage.addListener((message) => {
    if (message?.type === "start" && !run && ["tr", "en"].includes(message.source)) {
      const { source } = message;
      const saveTranscript = message.saveTranscript === true ? 1 : 0;
      if (activeMeeting && (activeMeeting.closing || activeMeeting.tabId !== tabId ||
          activeMeeting.documentId !== sender.documentId || activeMeeting.room !== room ||
          activeMeeting.source !== source || activeMeeting.saveTranscript !== saveTranscript ||
          activeMeeting.runs.has(direction))) {
        port.postMessage({ type: "ended", message: "Meetlate oturumu başka bir sekmede, ayarda veya aynı ses yönünde kullanımda." });
        return;
      }
      const meeting = activeMeeting ??= {
        tabId, documentId: sender.documentId, room, source, saveTranscript, runs: new Map(),
      };
      run = { port, direction, meeting, connected: true, starting: true, phase: "starting", pendingWav: 0, waitingWav: [] };
      meeting.runs.set(direction, run);
      meeting.opening ??= openSession(meeting);
      void start(run);
    }
    if (!run || run.phase === "closed") return;
    if (direction === "outgoing" && message?.type === "pcm") acceptFrame(run, message.audio);
    if (direction === "outgoing") acknowledgePlayback(run, message?.type);
    if (message?.type === "stop") {
      if (message.drain === true) drain(run);
      else finish(run);
    }
  });
  port.onDisconnect.addListener(() => {
    if (!run) return;
    run.connected = false;
    finish(run);
  });
});
