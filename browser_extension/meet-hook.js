(() => {
  const LiveAudio = globalThis.MeetlateLiveAudio;
  const frameBytes = 1024;
  const maxWavBytes = 4 * 1024 * 1024;
  const peers = new Set();
  const nativeReplace = RTCRtpSender.prototype.replaceTrack;
  let active;
  let status = "idle";
  let statusDetail = "";
  let workletUrl;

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

  globalThis.MeetlateRemoteAudioReceivers = () => {
    const receivers = new Map();
    for (const peer of peers) {
      if (peer.connectionState === "closed") peers.delete(peer);
      if (peer.connectionState !== "connected") continue;
      for (const { currentDirection, receiver } of peer.getTransceivers()) {
        const track = receiver?.track;
        if ((currentDirection === "sendrecv" || currentDirection === "recvonly") &&
            track?.kind === "audio" && track.readyState === "live") {
          receivers.set(track, receiver);
        }
      }
    }
    return [...receivers.values()];
  };

  function report(next, detail = "") {
    status = next;
    statusDetail = detail;
    window.postMessage({ channel: "meetlate:status", status, detail }, location.origin);
  }

  function sendMedia(run, type, frame) {
    window.postMessage({ channel: "meetlate:media", runId: run.id, type, frame }, location.origin,
      frame ? [frame] : []);
  }

  function isPhysicalMicrophone(track) {
    if (track?.kind !== "audio" || track.readyState !== "live") return false;
    const { deviceId, groupId } = track.getSettings();
    return Boolean(deviceId && (groupId || active?.inputDeviceIds?.has(deviceId)));
  }

  function microphoneSources(track) {
    if (track?.kind !== "audio" || track.readyState !== "live") return [];
    if (active?.fallbackTrack === track && active.fallbackSource.readyState === "live") return [active.fallbackSource];
    if (isPhysicalMicrophone(track)) return [track];
    return globalThis.MeetlateMicrophoneSources?.(track, isPhysicalMicrophone) ?? [];
  }

  function isMicrophone(track) {
    return microphoneSources(track).length > 0;
  }

  function isSending(transceiver) {
    return ["sendonly", "sendrecv"].includes(transceiver.currentDirection);
  }

  function sendingAudioTracks() {
    const candidates = [];
    for (const peer of peers) {
      if (peer.connectionState === "closed") peers.delete(peer);
      if (peer.connectionState !== "connected") continue;
      for (const transceiver of peer.getTransceivers()) {
        const { sender } = transceiver;
        const track = sender.track;
        if (!isSending(transceiver) || track?.kind !== "audio" || track.readyState !== "live" ||
            track === active?.route.track) continue;
        candidates.push({ peer, transceiver, sender, original: track });
      }
    }
    return candidates;
  }

  function microphoneSenders() {
    return sendingAudioTracks().filter(({ original }) => isMicrophone(original));
  }

  async function verifySingleSender(run) {
    const [candidate, extra] = sendingAudioTracks();
    const source = globalThis.MeetlateActiveMicrophone?.();
    if (!candidate || extra || !source || globalThis.MeetlateIsSharingDisplay?.() ||
        !candidate.original.enabled || candidate.original.muted || !candidate.sender.getStats) return;
    const stats = await candidate.sender.getStats().catch(() => null);
    if (!stats || active !== run || candidate.sender.track !== candidate.original ||
        globalThis.MeetlateActiveMicrophone?.() !== source || globalThis.MeetlateIsSharingDisplay?.()) return;
    const matches = [...stats.values()].some((item) => item.type === "outbound-rtp" && item.kind === "audio" &&
      item.active === true && stats.get(item.mediaSourceId)?.trackIdentifier === candidate.original.id);
    if (!matches) return;
    run.fallbackTrack = candidate.original;
    run.fallbackSource = source;
    return candidate;
  }

  async function findMicrophone(run) {
    void navigator.mediaDevices?.enumerateDevices?.().then((devices) => {
      run.inputDeviceIds = new Set(devices.filter(({ kind }) => kind === "audioinput").map(({ deviceId }) => deviceId));
    }).catch(() => {});
    // Meet may create or negotiate its audio sender after the panel has opened.
    for (let attempt = 0; active === run && attempt < 80; attempt++) {
      const candidates = microphoneSenders();
      if (candidates.length === 1) return candidates[0];
      if (candidates.length > 1) {
        throw new Error("Birden fazla mikrofon izi bulundu. Tek mikrofonla tekrar dene.");
      }
      if (attempt >= 5 && attempt % 5 === 0) {
        const verified = await verifySingleSender(run);
        if (verified) return verified;
      }
      await new Promise((resolve) => setTimeout(resolve, 100));
    }
    if (active === run) {
      const connected = [...peers].some((peer) => peer.connectionState === "connected");
      if (!connected) throw new Error("Meet henüz ses bağlantısı kurmadı. Karşı taraf görüşmeye katılınca tekrar dene.");
      const senders = sendingAudioTracks();
      if (!senders.length) throw new Error("Meet bağlantısı açık, fakat etkin giden ses izi yok.");
      const withDevice = senders.filter(({ original }) => Boolean(original.getSettings().deviceId)).length;
      throw new Error(`Giden ses izi var, mikrofon kaynağı doğrulanamadı. Ses izi: ${senders.length}, cihaz kimliği olan: ${withDevice}.`);
    }
  }

  function stop(detail) {
    const run = active;
    if (!run) return;
    clearInterval(run.monitor);
    clearTimeout(run.startTimeout);
    run.listeners?.abort();
    run.microphoneListeners?.abort();
    run.route.close();
    if (!run.stopped) sendMedia(run, "ended");
    run.stopped = true;
    if (!run.replacing && !run.switched) {
      active = undefined;
      report("idle", detail);
      return;
    }
    report("silent", detail);
  }

  function sameMicrophone(left, right) {
    if (left === right) return true;
    const { deviceId } = left.getSettings();
    return Boolean(deviceId && deviceId === right.getSettings().deviceId);
  }

  function watchMicrophone(run) {
    run.microphoneListeners?.abort();
    run.microphoneListeners = new AbortController();
    const options = { signal: run.microphoneListeners.signal };
    for (const track of new Set([run.original, ...microphoneSources(run.original)])) {
      track.addEventListener("mute", run.checkPlayback, options);
      track.addEventListener("ended", run.checkPlayback, options);
    }
  }

  function keepTranslationTrack(run, track) {
    if (!run.switched || run.stopped || status !== "live" || run.sender.track !== run.route.track ||
        !run.route.track.enabled || !track || track.readyState !== "live" || !track.enabled || track.muted) return false;
    if (track === run.route.track) return true;

    const previous = microphoneSources(run.original);
    const next = microphoneSources(track);
    const sameSources = previous.length === 1 && next.length === 1 && sameMicrophone(previous[0], next[0]);
    const sameFallback = run.fallbackSource && (!next.length || sameSources) && !globalThis.MeetlateIsSharingDisplay?.() &&
      globalThis.MeetlateActiveMicrophone?.() === run.fallbackSource && sameMicrophone(run.original, track);
    if (!sameSources && !sameFallback) return false;
    if (next.some((source) => !source.enabled || source.muted)) return false;

    try {
      run.route.setInputTracks([sameFallback ? run.fallbackSource : track]);
    } catch {
      return false;
    }
    if (sameFallback) run.fallbackTrack = track;
    else if (run.fallbackSource) {
      run.fallbackTrack = undefined;
      run.fallbackSource = undefined;
    }
    run.original = track;
    run.restoreTrack = track;
    watchMicrophone(run);
    return true;
  }

  RTCRtpSender.prototype.replaceTrack = function (track) {
    const run = active;
    if (run?.sender === this && (run.replacing || run.switched) &&
        (track == null || track.kind === "audio")) {
      if (keepTranslationTrack(run, track)) return Promise.resolve();
      // Remember Meet's latest choice, but let only an explicit user action
      // attach a microphone after live translation has taken over the sender.
      run.restoreTrack = track === run.route.track ? null : track;
      stop(track == null
        ? "Meet mikrofon bağlantısını kesti. Devam etmek için toplantı mikrofonuna dön."
        : "Meet farklı bir ses izi seçti. Devam etmek için toplantı mikrofonuna dön.");
      run.detach = nativeReplace.call(this, null);
      return run.detach;
    }
    return nativeReplace.call(this, track);
  };

  function canPlay(run) {
    const sources = microphoneSources(run.original);
    if (run.fallbackSource && (globalThis.MeetlateIsSharingDisplay?.() ||
        sendingAudioTracks().some(({ sender }) => sender !== run.sender))) return false;
    return run.peer.connectionState === "connected" &&
      isSending(run.transceiver) &&
      run.original.readyState === "live" && run.original.enabled && !run.original.muted &&
      sources.length > 0 && sources.every((track) => track.enabled && !track.muted) &&
      run.sender.track === (run.switched ? run.route.track : run.original);
  }

  async function prepare(id) {
    if (active || !navigator.userActivation.isActive ||
        !/^\/[a-z]{3}-[a-z]{4}-[a-z]{3}\/?$/.test(location.pathname)) return;
    if (!workletUrl) {
      window.postMessage({ channel: "meetlate:media", runId: id, type: "ended" }, location.origin);
      report("idle", "Eklenti ses modülüne erişilemedi. Sekmeyi eklenti güncellemesinden sonra bir kez yenile.");
      return;
    }
    let run;
    try {
      run = { id, route: new LiveAudio() };
      active = run;
      report("starting");
      run.startTimeout = setTimeout(() => stop("Tarayıcı veya yerel backend ses kanalını zamanında açamadı."), 35000);
      const context = run.route.context;
      const [candidate] = await Promise.all([findMicrophone(run), context.resume()]);
      if (active !== run) return;
      Object.assign(run, candidate, { restoreTrack: candidate.original });
      if (!run.original.enabled || run.original.muted) {
        throw new Error("Meet’te mikrofonu açıp tekrar dene.");
      }
      await run.route.prepare(workletUrl, run.fallbackSource ?? run.original, (frame) => {
        if (active === run && status === "live" && frame instanceof ArrayBuffer &&
            frame.byteLength === frameBytes) sendMedia(run, "pcm", frame);
      }, (detail) => {
        if (active === run && !run.stopped) stop(detail);
      });
      if (active !== run) return;
      if (!canPlay(run)) throw new Error("Mikrofon veya bağlantı durumu değişti.");
      run.prepared = true;
      sendMedia(run, "prepared");
    } catch (error) {
      if (active !== run) return;
      if (run) {
        stop(error instanceof DOMException ? "Tarayıcı mikrofon işleme modülünü açamadı." : error.message);
      } else {
        window.postMessage({ channel: "meetlate:media", runId: id, type: "ended" }, location.origin);
        report("idle", "Tarayıcı ses bağlamı açılamadı.");
      }
    }
  }

  async function start(run) {
    if (!run.prepared || run.replacing || run.switched || run.stopped) return;
    try {
      if (!canPlay(run) || microphoneSenders().length !== 1) {
        stop("Toplantının mikrofonu değişti. Mikrofonu kontrol edip tekrar başlat.");
        return;
      }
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
      run.route.start();
      report("live");
      run.checkPlayback = () => {
        if (!run.route.track.enabled && run.original.enabled) run.restoreTrack = null;
        if (!canPlay(run) || !run.route.track.enabled || run.route.context.state !== "running" ||
            microphoneSenders().length) {
          stop("Mikrofon veya bağlantı durumu değişti. Devam etmek için toplantı mikrofonuna dön.");
        }
      };
      run.listeners = new AbortController();
      const options = { signal: run.listeners.signal };
      watchMicrophone(run);
      run.peer.addEventListener("connectionstatechange", run.checkPlayback, options);
      run.route.context.addEventListener("statechange", run.checkPlayback, options);
      run.monitor = setInterval(run.checkPlayback, 25);
    } catch {
      run.replacing = false;
      if (active === run) stop("Google Meet giden ses izini değiştiremedi.");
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
        report("idle", "Meet’teki mikrofon durumunu kontrol et ve canlı çeviriyi yeniden başlat.");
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
        message?.channel !== "meetlate:command") return;
    // The isolated script sends this packaged resource during document_start.
    if (message.type === "configure" && !workletUrl && typeof message.url === "string" &&
        /^chrome-extension:\/\/[a-p]{32}\/audio\/pcm-worklet\.js$/.test(message.url)) {
      workletUrl = message.url;
    }
    if (message.type === "status") report(status, statusDetail);
    if (message.type === "restore") void restore();
    if (message.type === "prepare" && typeof message.runId === "string" &&
        /^[a-f0-9-]{36}$/.test(message.runId)) void prepare(message.runId);
    const run = active;
    if (!run || run.stopped || run.id !== message.runId) return;
    if (message.type === "start") void start(run);
    if (message.type === "stop") stop("Canlı çeviri durduruldu.");
    if (status !== "live") return;
    if (message.type === "ack") run.route.acknowledgeFrame();
    if (message.type === "wav" && message.wav instanceof ArrayBuffer &&
        message.wav.byteLength >= 44 && message.wav.byteLength <= maxWavBytes) {
      const fail = (detail) => { if (active === run && !run.stopped) stop(detail); };
      if (!run.route.enqueue(message.wav, () => sendMedia(run, "played"), fail)) sendMedia(run, "playback_dropped");
    }
  });
  window.addEventListener("pagehide", () => stop("Sekme kapandı."));
})();
