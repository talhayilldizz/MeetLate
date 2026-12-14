(() => {
  const { decode, encode, isWav, maxWavBytes } = globalThis.MeetlateAudioPayload;
  let active;

  function close(run) {
    if (active !== run) return;
    active = undefined;
    run.port.disconnect();
    run.route?.close();
    for (const track of run.stream?.getTracks() ?? []) track.stop();
  }

  function fail(run, message) {
    if (active !== run) return;
    try {
      run.port.postMessage({ type: "error", message });
    } finally {
      close(run);
    }
  }

  async function prepare(run, streamId) {
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: { mandatory: { chromeMediaSource: "tab", chromeMediaSourceId: streamId } },
      video: false,
    });
    if (active !== run) {
      for (const track of stream.getTracks()) track.stop();
      return false;
    }
    run.stream = stream;
    const tracks = stream.getAudioTracks();
    if (!tracks.length) throw new Error("Meet sekmesinden ses izi alınamadı.");
    for (const track of tracks) {
      track.addEventListener("ended", () => fail(run, "Meet sekmesinin ses yakalaması kesildi."), { once: true });
    }
    const route = run.route = new globalThis.MeetlateLiveAudio("local");
    await route.context.resume();
    if (active !== run) return false;
    // The tab capture suppresses original playback. Only translated WAV reaches this output.
    await route.prepare(chrome.runtime.getURL("audio/pcm-worklet.js"), tracks, (frame) => {
      if (active === run) run.port.postMessage({ type: "pcm", audio: encode(frame) });
    }, (message) => fail(run, message));
    return active === run;
  }

  chrome.runtime.onMessage.addListener((message, sender, reply) => {
    if (message?.type !== "meetlate:prepare-tab-audio" || sender.id !== chrome.runtime.id || sender.tab ||
        typeof message.streamId !== "string" || typeof message.token !== "string") return;
    if (active) {
      reply({ error: "Başka bir Meet sekmesinin sesi yakalanıyor." });
      return;
    }
    const port = chrome.runtime.connect({ name: "meetlate:tab-audio" });
    const run = active = { port };
    port.onDisconnect.addListener(() => close(run));
    port.onMessage.addListener((event) => {
      if (active !== run || !run.route) return;
      try {
        if (event.type === "ready") run.route.start();
        if (event.type === "ack") run.route.acknowledgeFrame();
        if (event.type === "wav") {
          const wav = decode(event.audio, maxWavBytes);
          if (!isWav(wav)) throw new Error("Gelen çeviri sesi geçersiz.");
          const queued = run.route.enqueue(wav, () => port.postMessage({ type: "played" }), (message) => fail(run, message));
          if (!queued) port.postMessage({ type: "playback_dropped" });
        }
      } catch (error) {
        fail(run, error.message);
      }
    });
    port.postMessage({ type: "attach", token: message.token });
    prepare(run, message.streamId).then(
      (ready) => reply({ ready }),
      (error) => {
        reply({ error: error.name === "NotAllowedError" ? "Meet sekmesinin ses izni alınamadı." : error.message });
        close(run);
      },
    );
    return true;
  });
})();
