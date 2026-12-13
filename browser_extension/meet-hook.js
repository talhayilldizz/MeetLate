(() => {
  const { WavRoute, isWav } = globalThis.MeetlateWav;
  const peers = new Set();
  const nativeReplace = RTCRtpSender.prototype.replaceTrack;
  let active;
  let status = "idle";
  let statusDetail = "";

  window.RTCPeerConnection = new Proxy(window.RTCPeerConnection, {
    construct(Original, args, NewTarget) {
      const peer = Reflect.construct(Original, args, NewTarget);
      peers.add(peer);
      peer.addEventListener("connectionstatechange", () => {
        if (peer.connectionState === "closed") peers.delete(peer);
      });
      return peer;
    },
  });

  function report(next, detail = "") {
    status = next;
    statusDetail = detail;
    window.postMessage({ channel: "meetlate:wav-status", status, detail }, location.origin);
  }

  function microphoneSenders() {
    const candidates = [];
    for (const peer of peers) {
      if (peer.connectionState !== "connected") continue;
      for (const transceiver of peer.getTransceivers()) {
        const { sender, currentDirection } = transceiver;
        const track = sender.track;
        if (!["sendonly", "sendrecv"].includes(currentDirection) || track?.kind !== "audio" ||
            track.readyState !== "live" || track === active?.route.track) continue;
        const { deviceId, groupId } = track.getSettings();
        if (deviceId && groupId) {
          candidates.push({ peer, transceiver, sender, original: track });
        }
      }
    }
    return candidates;
  }

  function stop(detail, canRestore = true) {
    const run = active;
    if (!run) return;
    run.canRestore &&= canRestore;
    clearInterval(run.monitor);
    clearTimeout(run.startTimeout);
    run.listeners?.abort();
    run.route.close();
    if (!run.replacing && !run.switched) {
      active = undefined;
      report("idle", detail);
      return;
    }
    run.stopped = true;
    report(run.canRestore ? "silent" : "reload", detail);
  }

  RTCRtpSender.prototype.replaceTrack = function (track) {
    if (active?.sender === this && (active.replacing || active.switched)) {
      // A platform mute, device switch or rejoin must cancel the current WAV.
      // Resolve the platform request with a detached sender so its mic stays off.
      stop("Meet ses izini değiştirdi. Mikrofona dönmek için sayfayı yenile.", false);
      return nativeReplace.call(this, null);
    }
    return nativeReplace.call(this, track);
  };

  function canPlay(run) {
    return run.peer.connectionState === "connected" &&
      ["sendonly", "sendrecv"].includes(run.transceiver.currentDirection) &&
      run.original.readyState === "live" && run.original.enabled && !run.original.muted &&
      run.sender.track === (run.switched ? run.route.track : run.original);
  }

  async function play(bytes) {
    if (active || !navigator.userActivation.isActive ||
        !/^\/[a-z]{3}-[a-z]{4}-[a-z]{3}\/?$/.test(location.pathname)) return;
    if (!isWav(bytes)) {
      report("idle", "En fazla 2 MB boyutunda geçerli bir RIFF WAV seç.");
      return;
    }
    const candidates = microphoneSenders();
    if (candidates.length !== 1) {
      report("idle", "Tek bir bağlı mikrofon izi gerekli. Toplantıya mikrofonla katıl ve gerekirse sekmeyi yenile.");
      return;
    }
    let run;
    try {
      run = { ...candidates[0], route: new WavRoute(), canRestore: true };
      active = run;
      report("starting");
      run.startTimeout = setTimeout(() => stop("Tarayıcı ses kanalını zamanında açamadı."), 5000);
      if (!canPlay(run)) throw new Error("Mikrofon toplantıda açık olmalı.");
      const context = run.route.context;
      await Promise.all([context.resume(), run.route.prepare(bytes)]);
      if (active !== run) return;
      if (!canPlay(run)) throw new Error("Mikrofon veya bağlantı durumu değişti.");
      run.replacing = true;
      await nativeReplace.call(run.sender, run.route.track);
      run.switched = true;
      run.replacing = false;
      clearTimeout(run.startTimeout);
      if (run.stopped) return;
      if (!canPlay(run) || microphoneSenders().length) {
        stop("Toplantının ses bağlantısı değişti.", false);
        return;
      }
      run.route.play(() => stop("WAV bitti. Giden ses kapalı."));
      report("playing");
      const checkPlayback = () => {
        if (!canPlay(run) || !run.route.track.enabled || context.state !== "running" ||
            microphoneSenders().length) {
          stop("Mikrofon veya bağlantı durumu değişti.", false);
        }
      };
      run.listeners = new AbortController();
      const options = { signal: run.listeners.signal };
      run.original.addEventListener("mute", checkPlayback, options);
      run.original.addEventListener("ended", checkPlayback, options);
      run.peer.addEventListener("connectionstatechange", checkPlayback, options);
      context.addEventListener("statechange", checkPlayback, options);
      run.monitor = setInterval(checkPlayback, 25);
    } catch (error) {
      if (active !== run) return;
      if (run) {
        run.replacing = false;
        stop(error instanceof DOMException ? "WAV açılamadı veya WebRTC izi değiştirilemedi." : error.message);
      } else {
        report("idle", "Tarayıcı ses bağlamı açılamadı.");
      }
    }
  }

  async function restore() {
    const run = active;
    if (status !== "silent" || run.restoring || run.replacing || !navigator.userActivation.isActive) return;
    if (!run.canRestore || !canPlay(run) || microphoneSenders().length) {
      stop("Mikrofona dönmek için sayfayı yenile.", false);
      return;
    }
    run.restoring = true;
    report("restoring");
    try {
      await nativeReplace.call(run.sender, run.original);
      if (!run.canRestore) {
        run.restoring = false;
        return;
      }
      active = undefined;
      report("idle", "Toplantının mikrofonu geri açıldı.");
    } catch {
      run.restoring = false;
      stop("Mikrofona dönmek için sayfayı yenile.", false);
    }
  }

  window.addEventListener("message", (event) => {
    const message = event.data;
    if (event.source !== window || event.origin !== location.origin ||
        message?.channel !== "meetlate:wav-command") return;
    if (message.type === "status") report(status, statusDetail);
    if (message.type === "play") void play(message.wav);
    if (message.type === "stop") stop("WAV durduruldu.");
    if (message.type === "restore") void restore();
  });
  window.addEventListener("pagehide", () => stop("Sekme kapandı.", false));
})();
