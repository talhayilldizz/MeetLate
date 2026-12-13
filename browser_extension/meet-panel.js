(() => {
  const { frameBytes, maxWavBytes, encode, decode, isWav } = globalThis.MeetlateAudioPayload;
  const statusLabels = {
    connecting: "Panel bağlanıyor",
    idle: "Hazır",
    starting: "Bağlanıyor",
    live: "Çeviri açık",
    silent: "Giden ses kapalı",
    restoring: "Mikrofona dönülüyor",
    stopping: "Kapanıyor",
    attention: "Kontrol gerekli",
  };
  let panel;
  let expandPanel;

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  function makeButton(label, variant) {
    const button = element("button", variant ? `ml-button ml-button--${variant}` : "ml-button", label);
    button.type = "button";
    return button;
  }

  function makeIncomingDiagnostics() {
    const root = element("details", "ml-incoming-diagnostics");
    const output = element("pre", "", "Ölçüm için gelen çeviriyi başlat.");
    root.append(element("summary", "", "Gelen ses tanılaması"), output);

    function level(value) {
      return value === null ? "−∞ dBFS" : `${value.toFixed(1)} dBFS`;
    }

    function inputLevel(amplitude) {
      if (amplitude === null) return "ölçüm yok";
      return level(amplitude > 0 ? 20 * Math.log10(amplitude) : null);
    }

    function inputLines(inputs) {
      if (!inputs.length) return ["İz başına ölçüm bekleniyor."];
      const matched = inputs.filter((input) => input.matched).length;
      const players = { none: "yok", blocked: "engellendi", pending: "açılıyor", playing: "açık" };
      return [
        `Meet oynatıcısıyla eşleşen iz · ${matched} / ${inputs.length}`,
        ...inputs.flatMap((input, index) => [
          `İz ${index + 1} · ${input.matched ? "Meet oynatıcısıyla eşleşti" : `Yardımcı sessiz oynatıcı ${players[input.player]}`}`,
          `RTP paket ${input.packets ?? "—"} · RTP seviyesi ${inputLevel(input.rtpPeak)} · Web Audio girişi ${inputLevel(input.sourcePeak)}`,
        ]),
      ];
    }

    function sample(run, final = false) {
      const measured = run.meter.takeWindow();
      if (!final || measured.windowFrames || !run.level) run.level = measured;
      const { windowFrames, rms, peak, maxPeak } = run.level;
      output.textContent = [
        `Uzak iz (etkin / toplam) · ${run.audibleTracks} / ${run.totalTracks}`,
        `PCM (son ölçüm / toplam) · ${windowFrames} / ${run.meter.frames}`,
        `WebSocket’e verilen kare · ${run.meter.sent}`,
        `Son PCM RMS / tepe · ${windowFrames ? `${level(rms)} / ${level(peak)}` : "Kare yok"}`,
        `Oturum tepe seviyesi · ${run.meter.frames ? level(maxPeak) : "Kare yok"}`,
        `Algılanan konuşma · ${run.speechStarts}`,
        `Backend’in son olayı · ${run.backendEvent}`,
        `Alınan / oynatılan WAV · ${run.receivedWav} / ${run.playedWav}`,
        "",
        ...inputLines(run.inputStats),
      ].join("\n");
    }

    return { root, sample };
  }

  function validInputStats(inputs) {
    const amplitude = (value) => Number.isFinite(value) && value >= 0 && value <= 1;
    return Array.isArray(inputs) && inputs.length <= 12 && inputs.every((input) => (
      typeof input?.matched === "boolean" && ["none", "blocked", "pending", "playing"].includes(input.player) &&
      (input.packets === null || (Number.isSafeInteger(input.packets) && input.packets >= 0)) &&
      (input.rtpPeak === null || amplitude(input.rtpPeak)) && amplitude(input.sourcePeak)
    ));
  }

  function send(direction, type, fields = {}, transfer = []) {
    const channel = direction === "incoming" ? "meetlate:incoming-command" : "meetlate:command";
    window.postMessage({ channel, type, ...fields }, location.origin, transfer);
  }

  for (const direction of ["outgoing", "incoming"]) {
    send(direction, "configure", { url: chrome.runtime.getURL("audio/pcm-worklet.js") });
  }

  function createFlow(direction, getOptions, update, onClose) {
    const incoming = direction === "incoming";
    const label = incoming ? "Gelen" : "Giden";
    const defaults = {
      idle: incoming ? "Karşı tarafın çevirisini bu bilgisayarda duy." : "Mikrofonunu çevirip toplantıya gönder.",
      starting: "Yerel backend’e bağlanılıyor…",
      live: incoming ? "Gelen çeviri kulaklığa gönderilecek." : "Çeviri açık. Bir cümle söyle ve kısa bir ara ver.",
      silent: "Giden ses kapalı. İstersen toplantı mikrofonuna dönebilirsin.",
      restoring: "Toplantı mikrofonuna dönülüyor…",
    };
    const statusChannel = incoming ? "meetlate:incoming-status" : "meetlate:status";
    const mediaChannel = incoming ? "meetlate:incoming-media" : "meetlate:media";
    const root = element("section", "ml-flow");
    root.dataset.direction = direction;
    const header = element("div", "ml-flow-heading");
    const badge = element("span", "ml-state");
    header.append(element("h3", "", `${label} çeviri`), badge);
    const status = element("p", "ml-panel-status");
    status.setAttribute("role", "status");
    const buttons = element("div", "ml-panel-actions");
    const start = makeButton(`${label} çeviriyi başlat`, "primary");
    const stop = makeButton(`${label} çeviriyi durdur`, "stop");
    const restore = incoming ? null : makeButton("Toplantı mikrofonuna dön");
    buttons.append(start, stop);
    if (restore) buttons.append(restore);
    const dropped = element("p", "ml-panel-warning");
    dropped.setAttribute("role", "status");
    dropped.hidden = true;
    root.append(header, status, buttons, dropped);
    const diagnostics = incoming ? makeIncomingDiagnostics() : null;
    if (diagnostics) root.append(diagnostics.root);

    let run;
    let state = "connecting";
    let detail = "Toplantı ses bağlantısı aranıyor…";
    let notice = "";

    function render() {
      const restoring = state === "silent" || state === "restoring";
      const active = Boolean(run) && !restoring;
      const visibleState = run?.halted && !restoring ? "stopping" :
        active && state === "idle" ? "starting" : notice && state === "idle" ? "attention" : state;
      badge.dataset.state = visibleState;
      badge.textContent = statusLabels[visibleState];
      status.textContent = notice || detail || defaults[state] ||
        "Panel bağlantısı kurulamadı. Meet sekmesini yenile.";
      start.hidden = active || restoring;
      start.disabled = Boolean(run) || state !== "idle";
      stop.hidden = !active;
      stop.disabled = Boolean(run?.halted);
      stop.textContent = stop.disabled ? "Çeviri duruyor…" : `${label} çeviriyi durdur`;
      if (restore) {
        restore.hidden = !restoring;
        restore.disabled = state === "restoring";
        restore.textContent = restore.disabled ? "Mikrofona dönülüyor…" : "Toplantı mikrofonuna dön";
      }
    }

    function close(current, message) {
      if (run !== current) return;
      run = undefined;
      clearTimeout(current.timeout);
      if (diagnostics) {
        clearInterval(current.meterTimer);
        diagnostics.sample(current, true);
      }
      current.port?.disconnect();
      if (message) notice = message;
      onClose();
      update();
    }

    function stopLocal(current) {
      current.halted = true;
      send(direction, "stop", { runId: current.id });
      update();
    }

    function stopTranslation(event) {
      if (!event.isTrusted || !run || run.halted) return;
      run.drain = true;
      stopLocal(run);
    }

    function openBackend(current) {
      current.port = chrome.runtime.connect({ name: `meetlate:${direction}` });
      current.port.onMessage.addListener((message) => {
        if (run !== current) return;
        if (diagnostics) {
          if (message.type === "ack") current.meter.sent++;
          if (message.type === "wav") current.receivedWav++;
          if (message.type === "speech_start") current.speechStarts++;
          if (["ready", "speech_start", "speech_end", "speech_discarded", "translation_completed",
            "translation_failed", "queue_full", "wav"].includes(message.type)) {
            current.backendEvent = message.type === "ready" ? "stream_ready" : message.type;
          }
        }
        if (message.type === "halt" || message.type === "ended") {
          if (!current.halted) {
            current.remoteStop = true;
            stopLocal(current);
          }
          if (current.remoteStop || message.message.includes("kapatılamadı")) notice = message.message;
          if (message.type === "ended") close(current);
          else update();
          return;
        }
        if (current.halted) return;
        if (message.type === "ready") {
          current.ready = true;
          send(direction, "start", { runId: current.id });
        }
        if (message.type === "ack") send(direction, "ack", { runId: current.id });
        if (message.type === "wav") {
          const wav = decode(message.audio, maxWavBytes);
          if (!isWav(wav)) {
            notice = "Çeviri sesi eklentiye bozuk ulaştı.";
            stopLocal(current);
            return;
          }
          send(direction, "wav", { runId: current.id, wav }, [wav]);
          detail = incoming ? "Çeviri sesi kulaklıkta oynatılıyor." : "Çeviri sesi toplantıya gönderiliyor.";
          update();
        }
        if (message.type === "speech_start") {
          detail = incoming ? "Karşı tarafın konuşması algılandı." : "Konuşma algılandı.";
          update();
        }
        if (message.type === "speech_end") {
          detail = "Yerel backend konuşmayı çeviriyor…";
          update();
        }
        if (message.type === "speech_discarded" || message.type === "translation_failed") {
          detail = "Bu konuşma bölümü çevrilemedi.";
          update();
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
      const current = { id: crypto.randomUUID(), ...getOptions(), dropped: 0 };
      run = current;
      if (diagnostics) {
        current.meter = new globalThis.MeetlatePcmMeter();
        current.totalTracks = 0;
        current.audibleTracks = 0;
        current.inputStats = [];
        current.backendEvent = "Bekleniyor";
        current.speechStarts = 0;
        current.receivedWav = 0;
        current.playedWav = 0;
        diagnostics.sample(current);
        current.meterTimer = setInterval(() => diagnostics.sample(current), 1000);
      }
      notice = "";
      dropped.hidden = true;
      current.timeout = setTimeout(() => {
        stopLocal(current);
        close(current, "Meet ses izi veya yerel backend zamanında yanıt vermedi.");
      }, 36000);
      update();
      send(direction, "prepare", { runId: current.id });
    });
    stop.addEventListener("click", stopTranslation);
    restore?.addEventListener("click", (event) => {
      if (!event.isTrusted) return;
      notice = "";
      send(direction, "restore");
    });
    window.addEventListener("message", (event) => {
      const data = event.data;
      if (event.source !== window || event.origin !== location.origin) return;
      if (data?.channel === statusChannel && Object.hasOwn(defaults, data.status) &&
          typeof data.detail === "string" && data.detail.length <= 200) {
        state = data.status;
        detail = data.detail;
        if (state === "live" && run?.ready) clearTimeout(run.timeout);
        update();
        return;
      }
      if (data?.channel !== mediaChannel || !run || data.runId !== run.id) return;
      if (diagnostics && data.type === "track_stats" && Number.isInteger(data.total) &&
          Number.isInteger(data.audible) && data.audible >= 0 && data.audible <= data.total &&
          data.total <= 1024) {
        run.totalTracks = data.total;
        run.audibleTracks = data.audible;
      }
      if (diagnostics && data.type === "input_stats" && validInputStats(data.inputs)) {
        run.inputStats = data.inputs;
      }
      if (data.type === "ended") {
        run.halted = true;
        clearTimeout(run.timeout);
        if (run.port) run.port.postMessage({ type: "stop", drain: run.drain === true });
        else close(run);
        return;
      }
      if (run.halted) return;
      if (data.type === "prepared" && !run.port) openBackend(run);
      if (!run.ready || state !== "live") return;
      if (data.type === "pcm" && data.frame instanceof ArrayBuffer && data.frame.byteLength === frameBytes) {
        if (diagnostics) run.meter.add(data.frame);
        run.port.postMessage({ type: "pcm", audio: encode(data.frame) });
      }
      if (data.type === "played") {
        if (diagnostics) run.playedWav++;
        run.port.postMessage({ type: "played" });
      }
    });
    window.addEventListener("pagehide", () => { if (run) close(run); });
    send(direction, "status");
    setTimeout(() => { if (state === "connecting") { detail = ""; update(); } }, 1000);
    return {
      root, render, stopTranslation,
      get running() { return Boolean(run); },
      get stoppable() { return Boolean(run) && !run.halted; },
    };
  }

  function openPanel() {
    if (panel) {
      if (!panel.isConnected) document.body.append(panel);
      expandPanel();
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
    const titles = element("div");
    titles.append(element("h2", "ml-title", "Meetlate"), element("p", "ml-subtitle", "Canlı ses çevirisi"));
    brand.append(mark, titles);
    const toggle = makeButton("");
    toggle.classList.add("ml-panel-toggle");
    toggle.setAttribute("aria-controls", "meetlate-controls");
    header.append(brand, toggle);
    const summary = element("div", "ml-panel-summary");
    const badge = element("span", "ml-state");
    badge.setAttribute("role", "status");
    const compactDirection = element("span", "ml-compact-direction");
    const quickStop = makeButton("Durdur", "stop");
    quickStop.classList.add("ml-quick-stop");
    summary.append(badge, compactDirection, quickStop);

    const controls = element("div");
    controls.id = "meetlate-controls";
    const label = element("label", "", "Benim dilim → karşı tarafın dili");
    label.htmlFor = "meetlate-language";
    const languages = element("select");
    languages.id = label.htmlFor;
    for (const [value, name] of [["tr", "Türkçe → İngilizce"], ["en", "İngilizce → Türkçe"]]) {
      const option = element("option", "", name);
      option.value = value;
      languages.append(option);
    }
    const transcriptOption = element("label", "ml-transcript-option");
    const transcriptCheckbox = element("input");
    transcriptCheckbox.type = "checkbox";
    transcriptOption.append(transcriptCheckbox, "Konuşma dökümünü yerel olarak kaydet");

    let expanded = true;
    let saveTranscript = false;
    const getOptions = () => ({ source: languages.value, saveTranscript });
    const onClose = () => { if (!flows.some((flow) => flow.running)) saveTranscript = false; };
    const flows = ["outgoing", "incoming"].map((direction) => createFlow(direction, getOptions, render, onClose));
    controls.append(label, languages, transcriptOption, ...flows.map((flow) => flow.root));
    panel.append(header, summary, controls);
    document.body.append(panel);

    function render() {
      const focused = document.activeElement;
      for (const flow of flows) flow.render();
      const [outgoing, incoming] = flows;
      const count = flows.filter((flow) => flow.stoppable).length;
      badge.dataset.state = count ? "live" : "idle";
      badge.textContent = count === 2 ? "İki yön etkin" : outgoing.stoppable ?
        "Giden çeviri etkin" : incoming.stoppable ? "Gelen çeviri etkin" : "Çeviri kapalı";
      const source = languages.value === "tr" ? "TR" : "EN";
      const target = source === "TR" ? "EN" : "TR";
      compactDirection.textContent = count === 2 ? `${source} ↔ ${target}` : incoming.stoppable ?
        `${target} → ${source}` : `${source} → ${target}`;
      quickStop.hidden = !count;
      quickStop.textContent = count === 2 ? "İkisini durdur" : "Durdur";
      summary.hidden = expanded;
      controls.hidden = !expanded;
      toggle.setAttribute("aria-expanded", String(expanded));
      toggle.setAttribute("aria-label", expanded ? "Meetlate panelini küçült" : "Meetlate panelini genişlet");
      languages.disabled = flows.some((flow) => flow.running);
      transcriptCheckbox.checked = saveTranscript;
      transcriptCheckbox.disabled = languages.disabled;

      if (panel.contains(focused) && focused.closest("[hidden]")) {
        const next = expanded && focused.closest(".ml-flow")?.querySelector(".ml-panel-actions button:not([hidden]):not(:disabled)");
        (next || toggle).focus();
      }
    }

    expandPanel = () => { expanded = true; render(); };
    toggle.addEventListener("click", () => { expanded = !expanded; render(); });
    quickStop.addEventListener("click", (event) => { for (const flow of flows) flow.stopTranslation(event); });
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
