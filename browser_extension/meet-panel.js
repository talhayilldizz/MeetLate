(() => {
  const { frameBytes, maxWavBytes, encode, decode, isWav } = globalThis.MeetlateAudioPayload;
  const states = {
    idle: "Meet’te mikrofon açıkken çeviriyi başlat.",
    starting: "Yerel backend’e bağlanılıyor. Başlayana kadar Meet mikrofonu normal çalışır.",
    live: "Çeviri açık. Bir cümle söyle ve kısa bir ara ver.",
    silent: "Giden ses kapalı. İstersen toplantı mikrofonuna dönebilirsin.",
    restoring: "Toplantı mikrofonuna dönülüyor…",
  };
  let panel;

  function send(type, fields = {}, transfer = []) {
    window.postMessage({ channel: "meetlate:command", type, ...fields }, location.origin, transfer);
  }

  send("configure", { url: chrome.runtime.getURL("audio/pcm-worklet.js") });

  function makeButton(label) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = label;
    return button;
  }

  function openPanel() {
    if (panel) {
      if (!panel.isConnected) document.body.append(panel);
      panel.focus();
      return;
    }
    panel = document.createElement("section");
    panel.id = "meetlate-live-panel";
    panel.tabIndex = -1;
    panel.setAttribute("aria-label", "Meetlate canlı çeviri");
    const heading = document.createElement("h2");
    heading.textContent = "Meetlate canlı çeviri";
    const label = document.createElement("label");
    label.textContent = "Dil yönü";
    label.htmlFor = "meetlate-language";
    const languages = document.createElement("select");
    languages.id = label.htmlFor;
    for (const [value, name] of [["tr", "Türkçe → İngilizce"], ["en", "İngilizce → Türkçe"]]) {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = name;
      languages.append(option);
    }
    const start = makeButton("Çeviriyi başlat");
    const stop = makeButton("Çeviriyi durdur");
    const restore = makeButton("Toplantı mikrofonuna dön");
    const status = document.createElement("p");
    status.setAttribute("role", "status");
    const dropped = document.createElement("p");
    dropped.hidden = true;
    panel.append(heading, label, languages, start, stop, restore, status, dropped);
    document.body.append(panel);

    let run;
    let state = "connecting";
    let detail = "Toplantı ses bağlantısı aranıyor…";
    let notice = "";

    function render() {
      status.textContent = notice || detail || states[state] ||
        "Panel bağlantısı kurulamadı. Bu sekme eklentiden önce açıldıysa bir kez yenile.";
      start.disabled = Boolean(run) || state !== "idle";
      languages.disabled = start.disabled;
      stop.disabled = !run || run.halted;
      restore.disabled = state !== "silent";
    }

    function close(current, message) {
      if (run !== current) return;
      run = undefined;
      clearTimeout(current.timeout);
      current.port?.disconnect();
      if (message) notice = message;
      render();
    }

    function stopLocal(current) {
      current.halted = true;
      send("stop", { runId: current.id });
      render();
    }

    function openBackend(current) {
      current.port = chrome.runtime.connect({ name: "meetlate:outgoing" });
      current.port.onMessage.addListener((message) => {
        if (run !== current) return;
        if (message.type === "halt" || message.type === "ended") {
          if (!current.halted) {
            current.remoteStop = true;
            stopLocal(current);
          }
          if (current.remoteStop || message.message.includes("kapatılamadı")) {
            notice = message.message;
          }
          if (message.type === "ended") close(current);
          else render();
          return;
        }
        if (current.halted) return;
        if (message.type === "ready") {
          current.ready = true;
          send("start", { runId: current.id });
        }
        if (message.type === "ack") send("ack", { runId: current.id });
        if (message.type === "wav") {
          const wav = decode(message.audio, maxWavBytes);
          if (!isWav(wav)) {
            notice = "Çeviri sesi eklentiye bozuk ulaştı.";
            stopLocal(current);
            return;
          }
          send("wav", { runId: current.id, wav }, [wav]);
          detail = "Çeviri sesi toplantıya gönderiliyor.";
          render();
        }
        if (message.type === "speech_start") {
          detail = "Konuşma algılandı.";
          render();
        }
        if (message.type === "speech_end") {
          detail = "Yerel backend konuşmayı çeviriyor…";
          render();
        }
        if (message.type === "speech_discarded" || message.type === "translation_failed") {
          detail = "Bu konuşma bölümü çevrilemedi. Tekrar konuşabilirsin.";
          render();
        }
        if (message.type === "queue_full") {
          dropped.hidden = false;
          dropped.textContent = `Backend kuyruğu dolduğu için atlanan bölüm: ${++current.dropped}`;
        }
      });
      current.port.onDisconnect.addListener(() => {
        if (run !== current) return;
        stopLocal(current);
        close(current, "Yerel ses bağlantısı kapandı. Tekrar bağlanmak için çeviriyi başlat.");
      });
      current.port.postMessage({ type: "start", source: current.source });
    }

    start.addEventListener("click", (event) => {
      if (!event.isTrusted || run || state !== "idle") return;
      const current = { id: crypto.randomUUID(), source: languages.value, dropped: 0 };
      run = current;
      notice = "";
      dropped.hidden = true;
      current.timeout = setTimeout(() => {
        stopLocal(current);
        close(current, "Mikrofon veya yerel backend zamanında yanıt vermedi.");
      }, 36000);
      render();
      send("prepare", { runId: current.id });
    });
    stop.addEventListener("click", (event) => {
      if (!event.isTrusted || !run || run.halted) return;
      run.drain = true;
      stopLocal(run);
    });
    restore.addEventListener("click", (event) => {
      if (!event.isTrusted) return;
      notice = "";
      send("restore");
    });
    window.addEventListener("message", (event) => {
      const data = event.data;
      if (event.source !== window || event.origin !== location.origin) return;
      if (data?.channel === "meetlate:status" && Object.hasOwn(states, data.status) &&
          typeof data.detail === "string" && data.detail.length <= 200) {
        state = data.status;
        detail = data.detail;
        if (state === "live" && run?.ready) clearTimeout(run.timeout);
        render();
        return;
      }
      if (data?.channel !== "meetlate:media" || !run || data.runId !== run.id) return;
      if (data.type === "ended") {
        run.halted = true;
        clearTimeout(run.timeout);
        if (run.port) run.port.postMessage({ type: "stop", drain: run.drain === true });
        else close(run);
        return;
      }
      if (run.halted) return;
      if (data.type === "prepared" && !run.port) openBackend(run);
      if (!run.ready) return;
      if (data.type === "pcm" && state === "live" && data.frame instanceof ArrayBuffer &&
          data.frame.byteLength === frameBytes) {
        run.port.postMessage({ type: "pcm", audio: encode(data.frame) });
      }
      if (data.type === "played" && state === "live") run.port.postMessage({ type: "played" });
    });
    window.addEventListener("pagehide", () => { if (run) close(run); });
    render();
    send("status");
    setTimeout(() => {
      if (state !== "connecting") return;
      detail = "";
      render();
    }, 1000);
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
