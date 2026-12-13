(() => {
  const { frameBytes, maxWavBytes, encode, decode, isWav } = globalThis.MeetlateAudioPayload;
  const states = {
    idle: "Meet’te mikrofon açıkken çeviriyi başlat.",
    starting: "Yerel backend’e bağlanılıyor. Başlayana kadar Meet mikrofonu normal çalışır.",
    live: "Çeviri açık. Bir cümle söyle ve kısa bir ara ver.",
    silent: "Giden ses kapalı. İstersen toplantı mikrofonuna dönebilirsin.",
    restoring: "Toplantı mikrofonuna dönülüyor…",
  };
  const statusLabels = {
    connecting: "Panel bağlanıyor",
    idle: "Hazır",
    starting: "Bağlanıyor",
    live: "Çeviri açık",
    silent: "Giden ses kapalı",
    restoring: "Mikrofona dönülüyor",
  };
  let panel;
  let expandPanel;

  function send(type, fields = {}, transfer = []) {
    window.postMessage({ channel: "meetlate:command", type, ...fields }, location.origin, transfer);
  }

  send("configure", { url: chrome.runtime.getURL("audio/pcm-worklet.js") });

  function makeButton(label, variant = "") {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = label;
    button.className = variant ? `ml-button ml-button--${variant}` : "ml-button";
    return button;
  }

  function openPanel() {
    if (panel) {
      if (!panel.isConnected) document.body.append(panel);
      expandPanel();
      panel.focus();
      return;
    }
    panel = document.createElement("section");
    panel.id = "meetlate-live-panel";
    panel.className = "meetlate-shell";
    panel.tabIndex = -1;
    panel.setAttribute("aria-label", "Meetlate canlı çeviri");

    const header = document.createElement("header");
    header.className = "ml-panel-header";
    const brand = document.createElement("div");
    brand.className = "ml-heading";
    const mark = document.createElement("span");
    mark.className = "ml-mark";
    mark.setAttribute("aria-hidden", "true");
    const titles = document.createElement("div");
    const heading = document.createElement("h2");
    heading.className = "ml-title";
    heading.textContent = "Meetlate";
    const subtitle = document.createElement("p");
    subtitle.className = "ml-subtitle";
    subtitle.textContent = "Giden ses çevirisi";
    titles.append(heading, subtitle);
    brand.append(mark, titles);
    const toggle = makeButton("");
    toggle.classList.add("ml-panel-toggle");
    toggle.setAttribute("aria-controls", "meetlate-controls");
    header.append(brand, toggle);

    const summary = document.createElement("div");
    summary.className = "ml-panel-summary";
    const badge = document.createElement("span");
    badge.className = "ml-state";
    const direction = document.createElement("span");
    direction.className = "ml-compact-direction";
    const quickStop = makeButton("Durdur", "stop");
    quickStop.classList.add("ml-quick-stop");
    quickStop.setAttribute("aria-label", "Çeviriyi durdur");
    summary.append(badge, direction, quickStop);

    const controls = document.createElement("div");
    controls.id = "meetlate-controls";
    const status = document.createElement("p");
    status.className = "ml-panel-status";
    status.setAttribute("role", "status");
    const label = document.createElement("label");
    label.textContent = "Çeviri yönü";
    label.htmlFor = "meetlate-language";
    const languages = document.createElement("select");
    languages.id = label.htmlFor;
    for (const [value, name] of [["tr", "Türkçe → İngilizce"], ["en", "İngilizce → Türkçe"]]) {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = name;
      languages.append(option);
    }
    const transcriptOption = document.createElement("label");
    transcriptOption.className = "ml-transcript-option";
    const transcriptCheckbox = document.createElement("input");
    transcriptCheckbox.type = "checkbox";
    transcriptOption.append(transcriptCheckbox, "Konuşma dökümünü yerel olarak kaydet");
    const start = makeButton("Çeviriyi başlat", "primary");
    const stop = makeButton("Çeviriyi durdur", "stop");
    const restore = makeButton("Toplantı mikrofonuna dön");
    const actions = document.createElement("div");
    actions.className = "ml-panel-actions";
    actions.append(start, stop, restore);
    const dropped = document.createElement("p");
    dropped.className = "ml-panel-warning";
    dropped.setAttribute("role", "status");
    dropped.hidden = true;
    controls.append(status, label, languages, transcriptOption, actions, dropped);
    panel.append(header, summary, controls);
    document.body.append(panel);

    let run;
    let state = "connecting";
    let detail = "Toplantı ses bağlantısı aranıyor…";
    let notice = "";
    let expanded = true;
    let saveTranscript = false;

    function render() {
      const focused = document.activeElement;
      status.textContent = notice || detail || states[state] ||
        "Panel bağlantısı kurulamadı. Bu sekme eklentiden önce açıldıysa bir kez yenile.";
      const stopping = Boolean(run?.halted);
      const restoring = state === "silent" || state === "restoring";
      const active = Boolean(run) && !restoring;
      const visibleState = stopping && !restoring ? "stopping" : active && state === "idle" ? "starting" : state;

      badge.textContent = visibleState === "stopping" ? "Kapanıyor" : statusLabels[visibleState];
      badge.dataset.state = visibleState;
      if (notice && state === "idle" && !run) {
        badge.dataset.state = "attention";
        badge.textContent = "Kontrol gerekli";
      }
      direction.hidden = expanded;
      direction.textContent = languages.value === "tr" ? "TR → EN" : "EN → TR";
      direction.setAttribute("aria-label", languages.selectedOptions[0].textContent);
      controls.hidden = !expanded;
      toggle.setAttribute("aria-expanded", String(expanded));
      toggle.setAttribute("aria-label", expanded ? "Meetlate panelini küçült" : "Meetlate panelini genişlet");
      if (expanded) badge.removeAttribute("role");
      else badge.setAttribute("role", "status");

      languages.disabled = Boolean(run) || state !== "idle";
      transcriptCheckbox.checked = saveTranscript;
      transcriptCheckbox.disabled = languages.disabled;
      start.hidden = active || restoring;
      start.disabled = languages.disabled;
      stop.hidden = !active;
      stop.disabled = stopping;
      stop.textContent = stopping ? "Çeviri duruyor…" : "Çeviriyi durdur";
      quickStop.hidden = expanded || !active || stopping;
      restore.hidden = !restoring;
      restore.disabled = state === "restoring";
      restore.textContent = restore.disabled ? "Mikrofona dönülüyor…" : "Toplantı mikrofonuna dön";

      if (panel.contains(focused) && focused.closest("[hidden]")) {
        const next = expanded && [start, stop, restore].find((button) => !button.hidden && !button.disabled);
        (next || toggle).focus();
      }
    }

    expandPanel = () => { expanded = true; render(); };
    toggle.addEventListener("click", () => { expanded = !expanded; render(); });
    languages.addEventListener("change", render);
    transcriptCheckbox.addEventListener("click", (event) => {
      if (!event.isTrusted) {
        event.preventDefault();
        return;
      }
      saveTranscript = transcriptCheckbox.checked;
    });
    panel.addEventListener("keydown", (event) => {
      event.stopPropagation();
      if (event.key === "Escape" && expanded) {
        expanded = false;
        render();
        toggle.focus();
      }
    });

    function close(current, message) {
      if (run !== current) return;
      run = undefined;
      saveTranscript = false;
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
      current.port.postMessage({ type: "start", source: current.source, saveTranscript: current.saveTranscript });
    }

    start.addEventListener("click", (event) => {
      if (!event.isTrusted || run || state !== "idle") return;
      const current = { id: crypto.randomUUID(), source: languages.value, saveTranscript, dropped: 0 };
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
    function stopTranslation(event) {
      if (!event.isTrusted || !run || run.halted) return;
      run.drain = true;
      stopLocal(run);
    }
    stop.addEventListener("click", stopTranslation);
    quickStop.addEventListener("click", stopTranslation);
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
