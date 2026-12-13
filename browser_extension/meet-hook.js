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

  function isMicrophone(track) {
    if (track?.kind !== "audio" || track.readyState !== "live") return false;
    const { deviceId, groupId } = track.getSettings();
    return Boolean(deviceId && groupId);
  }

  function isSending(transceiver) {
    return ["sendonly", "sendrecv"].includes(transceiver.currentDirection);
  }

  function microphoneSenders() {
    const candidates = [];
    for (const peer of peers) {
      if (peer.connectionState === "closed") peers.delete(peer);
      if (peer.connectionState !== "connected") continue;
      for (const transceiver of peer.getTransceivers()) {
        const { sender } = transceiver;
        const track = sender.track;
        if (isSending(transceiver) && track !== active?.route.track && isMicrophone(track)) {
          candidates.push({ peer, transceiver, sender, original: track });
        }
      }
    }
    return candidates;
  }

  async function findMicrophone(run) {
    // Meet may create or negotiate its audio sender after the panel has opened.
    for (let attempt = 0; active === run && attempt < 20; attempt++) {
      const candidates = microphoneSenders();
      if (candidates.length === 1) return candidates[0];
      if (candidates.length > 1) {
        throw new Error("Birden fazla mikrofon izi bulundu. Tek mikrofonla tekrar dene.");
      }
      await new Promise((resolve) => setTimeout(resolve, 100));
    }
    if (active === run) {
      throw new Error("Mikrofon izi henüz hazır değil. Görüşmeye katıldığını ve mikrofonun açık olduğunu kontrol edip tekrar dene.");
    }
  }

  function stop(detail) {
    const run = active;
    if (!run) return;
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
    report("silent", detail);
  }

  RTCRtpSender.prototype.replaceTrack = function (track) {
    const run = active;
    if (run?.sender === this && (run.replacing || run.switched) &&
        (track == null || track.kind === "audio")) {
      // Remember Meet's latest choice, but let only an explicit user action
      // attach a microphone after WAV playback has taken over the sender.
      run.restoreTrack = track === run.route.track ? null : track;
      stop("Meet ses izini değiştirdi. Devam etmek için toplantı mikrofonuna dön.");
      run.detach = nativeReplace.call(this, null);
      return run.detach;
    }
    return nativeReplace.call(this, track);
  };

  function canPlay(run) {
    return run.peer.connectionState === "connected" &&
      isSending(run.transceiver) &&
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
    let run;
    try {
      run = { route: new WavRoute() };
      active = run;
      report("starting");
      run.startTimeout = setTimeout(() => stop("Tarayıcı ses kanalını zamanında açamadı."), 5000);
      const context = run.route.context;
      const [candidate] = await Promise.all([
        findMicrophone(run), context.resume(), run.route.prepare(bytes),
      ]);
      if (active !== run) return;
      Object.assign(run, candidate, { restoreTrack: candidate.original });
      if (!run.original.enabled || run.original.muted) {
        throw new Error("Meet’te mikrofonu açıp tekrar dene.");
      }
      if (!canPlay(run)) throw new Error("Mikrofon veya bağlantı durumu değişti.");
      run.replacing = true;
      await nativeReplace.call(run.sender, run.route.track);
      run.switched = true;
      run.replacing = false;
      clearTimeout(run.startTimeout);
      if (run.stopped) return;
      if (!canPlay(run) || microphoneSenders().length) {
        stop("Toplantının ses bağlantısı değişti. Devam etmek için toplantı mikrofonuna dön.");
        return;
      }
      run.route.play(() => stop("WAV bitti. Giden ses kapalı."));
      report("playing");
      const checkPlayback = () => {
        if (!run.route.track.enabled && run.original.enabled) run.restoreTrack = null;
        if (!canPlay(run) || !run.route.track.enabled || context.state !== "running" ||
            microphoneSenders().length) {
          stop("Mikrofon veya bağlantı durumu değişti. Devam etmek için toplantı mikrofonuna dön.");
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
    run.restoring = true;
    report("restoring");
    const detach = run.detach;
    try {
      await detach?.catch(() => {});
      if (detach !== run.detach) return;
      const track = run.sender.track;
      if (["closed", "failed"].includes(run.peer.connectionState) ||
          (track !== run.route.track && track !== null) || microphoneSenders().length ||
          (!isSending(run.transceiver) && run.restoreTrack === null)) {
        active = undefined;
        report("idle", "Meet’teki mikrofon durumunu kontrol et ve WAV denemesini yeniden başlat.");
        return;
      }
      if (run.peer.connectionState !== "connected" || !isSending(run.transceiver)) {
        report("silent", "Meet ses bağlantısı bekleniyor. Bağlantı gelince mikrofon düğmesini tekrar kullan.");
        return;
      }
      const microphone = isMicrophone(run.restoreTrack) ? run.restoreTrack : null;
      await nativeReplace.call(run.sender, microphone);
      if (detach !== run.detach) return;
      active = undefined;
      report("idle", microphone?.enabled && !microphone.muted
        ? "Toplantının mikrofonu geri bağlandı."
        : "Meet’te mikrofon kapalı. Devam etmek için Meet’in mikrofon düğmesini kullan.");
    } catch {
      if (detach !== run.detach) return;
      report("silent", "Mikrofon henüz geri bağlanamadı. Biraz bekleyip tekrar dene.");
    } finally {
      run.restoring = false;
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
  window.addEventListener("pagehide", () => stop("Sekme kapandı."));
})();
