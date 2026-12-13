(() => {
  const LiveAudio = globalThis.MeetlateLiveAudio;
  const findReceivers = globalThis.MeetlateRemoteAudioReceivers;
  const RemoteInputs = globalThis.MeetlateRemoteInputs;
  const maxTracks = 12;
  const room = /^\/[a-z]{3}-[a-z]{4}-[a-z]{3}\/?$/;
  let workletUrl;
  let active;
  let state = "idle";
  let detail = "";

  function report(next, message) {
    state = next;
    detail = message;
    window.postMessage({ channel: "meetlate:incoming-status", status: state, detail }, location.origin);
  }

  function send(run, type, frame) {
    window.postMessage({ channel: "meetlate:incoming-media", runId: run.id, type, frame }, location.origin,
      frame ? [frame] : []);
  }

  function updateTrackStats(run, tracks) {
    const total = tracks.length;
    const audible = tracks.filter((track) => track.enabled && !track.muted).length;
    if (run.totalTracks === total && run.audibleTracks === audible) return;
    run.totalTracks = total;
    run.audibleTracks = audible;
    window.postMessage({
      channel: "meetlate:incoming-media", runId: run.id, type: "track_stats", total, audible,
    }, location.origin);
  }

  function stop(run, message) {
    if (active !== run) return;
    active = undefined;
    clearInterval(run.monitor);
    clearInterval(run.statsTimer);
    clearTimeout(run.deadline);
    run.inputs.close();
    run.route?.close();
    send(run, "ended");
    report("idle", message);
  }

  async function prepare(id) {
    if (active || !room.test(location.pathname) || !navigator.userActivation.isActive) return;
    const run = { id, path: location.pathname, inputs: new RemoteInputs() };
    active = run;
    try {
      if (!workletUrl) throw new Error("Eklenti ses modülü yüklenemedi. Meet sekmesini yenile.");
      run.route = new LiveAudio("local");
      report("starting", "Meet’in gelen WebRTC ses izi aranıyor…");
      run.deadline = setTimeout(() => stop(run, "Yerel ses bağlantısı zaman aşımına uğradı."), 35000);
      const [tracks] = await Promise.all([waitForTracks(run), run.route.context.resume()]);
      if (active !== run) return;
      await run.route.prepare(workletUrl, tracks, (frame) => {
        if (active === run && state === "live" && frame instanceof ArrayBuffer &&
            frame.byteLength === 1024) send(run, "pcm", frame);
      }, (reason) => stop(run, reason));
      if (active !== run) return;
      run.prepared = true;
      send(run, "prepared");
    } catch (error) {
      stop(run, error instanceof DOMException ? "Tarayıcı gelen ses işleme modülünü açamadı." : error.message);
    }
  }

  async function waitForTracks(run) {
    for (let attempt = 0; active === run && attempt < 50; attempt++) {
      if (location.pathname !== run.path) throw new Error("Meet sekmesindeki toplantı değişti.");
      const tracks = findReceivers().map((receiver) => receiver.track);
      updateTrackStats(run, tracks);
      if (tracks.length > maxTracks) throw new Error("Meet çok sayıda gelen ses izi açtı.");
      if (tracks.length) return tracks;
      await new Promise((resolve) => setTimeout(resolve, 100));
    }
    if (active === run) {
      throw new Error("Meet’te uzak WebRTC ses izi bulunamadı. Karşı taraf görüşmeye katılınca tekrar dene.");
    }
  }

  function start(run) {
    if (!run.prepared || state !== "starting") return;
    try {
      const receivers = findReceivers();
      const tracks = receivers.map((receiver) => receiver.track);
      updateTrackStats(run, tracks);
      if (location.pathname !== run.path || !tracks.length || tracks.length > maxTracks) {
        stop(run, "Meet’in gelen ses izi değişti. Uzak ses bağlanınca tekrar başlat.");
        return;
      }
      run.inputs.update(receivers, run.route);
      run.route.start();
      clearTimeout(run.deadline);
      report("live", "Gelen çeviri kulaklığa gönderilecek.");
      run.statsTimer = setInterval(() => { void publishInputDetails(run); }, 1000);
      let lastTrack = performance.now();
      run.monitor = setInterval(() => {
        try {
          if (location.pathname !== run.path || run.route.context.state !== "running") {
            stop(run, "Meet veya yerel ses bağlantısı değişti.");
            return;
          }
          const receivers = findReceivers();
          const tracks = receivers.map((receiver) => receiver.track);
          updateTrackStats(run, tracks);
          if (tracks.length > maxTracks) {
            stop(run, "Meet çok sayıda gelen ses izi açtı.");
            return;
          }
          if (tracks.length) lastTrack = performance.now();
          else if (performance.now() - lastTrack > 5000) {
            stop(run, "Meet’te uzak WebRTC ses bağlantısı kesildi. Görüşmeye katılıp tekrar başlat.");
            return;
          }
          run.inputs.update(receivers, run.route);
        } catch {
          stop(run, "Meet’in gelen ses izi bağlanamadı.");
        }
      }, 250);
    } catch {
      stop(run, "Gelen çeviri ses bağlantısı başlatılamadı.");
    }
  }

  async function publishInputDetails(run) {
    if (run.readingInputs) return;
    run.readingInputs = true;
    try {
      const inputs = await run.inputs.snapshot();
      if (active === run) window.postMessage({
        channel: "meetlate:incoming-media", runId: run.id, type: "input_stats", inputs,
      }, location.origin);
    } finally {
      run.readingInputs = false;
    }
  }

  window.addEventListener("message", (event) => {
    const message = event.data;
    if (event.source !== window || event.origin !== location.origin ||
        message?.channel !== "meetlate:incoming-command") return;
    if (message.type === "configure" && !workletUrl && typeof message.url === "string" &&
        /^chrome-extension:\/\/[a-p]{32}\/audio\/pcm-worklet\.js$/.test(message.url)) workletUrl = message.url;
    if (message.type === "status") report(state, detail);
    if (message.type === "prepare" && typeof message.runId === "string" &&
        /^[a-f0-9-]{36}$/.test(message.runId)) void prepare(message.runId);
    const run = active;
    if (!run || run.id !== message.runId) return;
    if (message.type === "start") start(run);
    if (message.type === "stop") stop(run, "Gelen çeviri durduruldu.");
    if (state !== "live") return;
    if (message.type === "ack") run.route.acknowledgeFrame();
    if (message.type === "wav" && message.wav instanceof ArrayBuffer &&
        message.wav.byteLength >= 44 && message.wav.byteLength <= 4 * 1024 * 1024) {
      run.route.enqueue(message.wav, () => send(run, "played"), (reason) => stop(run, reason));
    }
  });
  window.addEventListener("pagehide", () => { if (active) stop(active, "Sekme kapandı."); });
})();
