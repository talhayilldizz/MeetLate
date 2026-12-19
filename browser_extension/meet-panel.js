(() => {
  const { frameBytes, maxWavBytes, encode, decode, isWav } = globalThis.MeetlateAudioPayload;
  let panel;

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  function send(type, fields = {}, transfer = []) {
    window.postMessage({ channel: "meetlate:command", type, ...fields }, location.origin, transfer);
  }

  send("configure", { url: chrome.runtime.getURL("audio/pcm-worklet.js") });

  function openPanel() {
    if (panel) {
      if (!panel.isConnected) document.body.append(panel);
      panel.focus();
      return;
    }
    panel = element("section", "meetlate-shell");
    panel.id = "meetlate-live-panel";
    panel.tabIndex = -1;
    panel.setAttribute("aria-label", "Meetlate canlı çeviri");

    const header = element("header", "ml-panel-header");
    const brand = element("div", "ml-heading");
    const mark = element("span", "ml-mark");
    mark.setAttribute("aria-hidden", "true");
    brand.append(mark, element("h2", "ml-title", "Meetlate"));
    header.append(brand);

    const controls = element("div");
    controls.id = "meetlate-controls";
    const actions = element("div", "ml-panel-actions");
    const action = element("button", "ml-button ml-button--primary", "Çeviriyi başlat");
    action.type = "button";
    actions.append(action);
    const status = element("p", "ml-panel-status");
    status.setAttribute("role", "status");
    controls.append(actions, status);
    panel.append(header, controls);
    document.body.append(panel);

    let outgoingState = "connecting";
    let notice = "";
    let run;

    function render() {
      const restoring = outgoingState === "restoring";
      const restore = outgoingState === "silent";
      action.textContent = run ? (run.stopping ? "Çeviri duruyor…" : "Çeviriyi durdur") :
        restoring ? "Mikrofona dönülüyor…" : restore ? "Toplantı mikrofonuna dön" : "Çeviriyi başlat";
      action.classList.toggle("ml-button--primary", !run);
      action.classList.toggle("ml-button--stop", Boolean(run));
      action.disabled = run ? run.stopping : outgoingState !== "idle" && !restore;
      status.textContent = notice;
      status.hidden = !notice;
    }

    function finish(current) {
      if (run !== current || !current.stopping || current.ports.size) return;
      clearTimeout(current.timeout);
      clearInterval(current.roomMonitor);
      run = undefined;
      render();
    }

    function stop(current, message, drain = false) {
      if (run !== current || current.stopping) return;
      current.stopping = true;
      if (message) notice = message;
      else notice = "";
      send("stop", { runId: current.id });
      for (const port of current.ports.values()) port.postMessage({ type: "stop", drain });
      finish(current);
      render();
    }

    function openBackend(current, direction) {
      const port = chrome.runtime.connect({ name: `meetlate:${direction}` });
      current.ports.set(direction, port);
      function removePort() {
        if (run !== current || current.ports.get(direction) !== port) return;
        current.ports.delete(direction);
        port.disconnect();
        stop(current, "Yerel ses bağlantısı kapandı. Çeviriyi yeniden başlat.");
        finish(current);
      }
      port.onDisconnect.addListener(removePort);
      port.onMessage.addListener((message) => {
        if (run !== current) return;
        if (message.type === "halt" || message.type === "ended") {
          stop(current, message.message);
          if (message.type === "ended") removePort();
          render();
          return;
        }
        if (current.stopping) return;
        if (message.type === "ready") {
          current.ready.add(direction);
          if (current.ready.size === 2) send("start", { runId: current.id });
        }
        if (direction === "outgoing" && message.type === "ack") send("ack", { runId: current.id });
        if (direction === "outgoing" && message.type === "wav") {
          const wav = decode(message.audio, maxWavBytes);
          if (!isWav(wav)) {
            stop(current, "Giden çeviri sesi geçersiz.");
            return;
          }
          send("wav", { runId: current.id, wav }, [wav]);
        }
        if (message.type === "translation_failed" || message.type === "speech_discarded") {
          notice = message.partial_audio === true
            ? "Bir konuşma bölümü kısmen çevrildi. Çeviri devam ediyor."
            : "Bir konuşma bölümü çevrilemedi.";
          render();
        }
        if (message.type === "translation_completed" && message.transcript_error) {
          notice = "Çeviri tamamlandı ancak konuşma dökümü kaydedilemedi.";
          render();
        }
        if (message.type === "queue_full") {
          notice = "Yerel çeviri kuyruğu dolduğu için bir bölüm atlandı.";
          render();
        }
        if (message.type === "playback_queue_full") {
          const label = direction === "incoming" ? "Gelen" : "Giden";
          const dropped = ++current.droppedAudio[direction];
          notice = `${label} ses kuyruğu doldu. Atlanan ses parçası: ${dropped}. Çeviri devam ediyor.`;
          render();
        }
      });
      port.postMessage({ type: "start" });
    }

    action.addEventListener("click", (event) => {
      if (!event.isTrusted) return;
      if (run) {
        stop(run, "", true);
        return;
      }
      if (outgoingState === "silent") {
        send("restore");
        return;
      }
      if (outgoingState !== "idle") return;
      const current = run = { id: crypto.randomUUID(),
        ports: new Map(), ready: new Set(), droppedAudio: { incoming: 0, outgoing: 0 } };
      notice = "İki ses yönü hazırlanıyor…";
      current.timeout = setTimeout(() => stop(current, "Meet ses bağlantısı zamanında yanıt vermedi."), 36000);
      const roomPath = location.pathname;
      current.roomMonitor = setInterval(() => {
        if (location.pathname !== roomPath) stop(current, "Meet toplantısı değişti. Çeviri durduruldu.");
      }, 250);
      // Keep the microphone preparation tied to the user's activation.
      send("prepare", { runId: current.id });
      try {
        openBackend(current, "incoming");
      } catch {
        stop(current, "Meetlate bağlantısı açılamadı. Meet sekmesini yenile.");
      }
      render();
    });

    window.addEventListener("message", (event) => {
      const data = event.data;
      if (event.source !== window || event.origin !== location.origin) return;
      if (data?.channel === "meetlate:status" && ["idle", "starting", "live", "silent", "restoring"].includes(data.status) &&
          typeof data.detail === "string" && data.detail.length <= 200) {
        outgoingState = data.status;
        if (data.status === "live" && run?.ready.size === 2) {
          clearTimeout(run.timeout);
          notice = "İki yönlü çeviri açık.";
        } else if (data.detail &&
                   (data.detail !== "Canlı çeviri durduruldu." || !notice)) {
          notice = data.detail;
        }
        render();
        return;
      }
      const current = run;
      if (data?.channel !== "meetlate:media" || !current || data.runId !== current.id || current.stopping) return;
      if (data.type === "ended") {
        stop(current, "Meet’in giden ses bağlantısı durdu.");
        return;
      }
      if (data.type === "prepared" && !current.ports.has("outgoing")) {
        try {
          openBackend(current, "outgoing");
        } catch {
          stop(current, "Meetlate bağlantısı açılamadı. Meet sekmesini yenile.");
        }
      }
      const port = current.ports.get("outgoing");
      if (!port || outgoingState !== "live") return;
      if (data.type === "pcm" && data.frame instanceof ArrayBuffer && data.frame.byteLength === frameBytes) {
        port.postMessage({ type: "pcm", audio: encode(data.frame) });
      }
      if (data.type === "played" || data.type === "playback_dropped") port.postMessage({ type: data.type });
    });

    window.addEventListener("pagehide", () => {
      for (const port of run?.ports.values() ?? []) port.disconnect();
    });
    send("status");
    setTimeout(() => {
      if (outgoingState !== "connecting") return;
      notice = "Meet ses bağlantısı hazır değil. Sekmeyi yenile.";
      render();
    }, 1000);
    render();
    panel.focus();
  }

  chrome.runtime.onMessage.addListener((message, sender, reply) => {
    if (window !== window.top || sender.id !== chrome.runtime.id ||
        sender.url !== chrome.runtime.getURL("popup.html") ||
        message?.type !== "meetlate:open-panel" || !document.body ||
        !/^\/[a-z]{3}-[a-z]{4}-[a-z]{3}\/?$/.test(location.pathname)) return;
    openPanel();
    reply(true);
  });
})();
