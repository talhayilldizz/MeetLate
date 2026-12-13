(() => {
  const channel = "meetlate:wav-command";
  const states = {
    idle: "Toplantıya mikrofon açıkken katıl ve kısa bir WAV seç.",
    starting: "Meet mikrofonu aranıyor ve WAV hazırlanıyor…",
    playing: "WAV toplantının ses kanalına gönderiliyor.",
    silent: "Giden ses kapalı.",
    restoring: "Toplantı mikrofonuna dönülüyor…",
  };
  let panel;

  function makeButton(label) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = label;
    return button;
  }

  function send(type, wav) {
    window.postMessage({ channel, type, wav }, location.origin, wav ? [wav] : []);
  }

  function openPanel() {
    if (panel) {
      if (!panel.isConnected) document.body.append(panel);
      panel.focus();
      return;
    }
    panel = document.createElement("section");
    panel.id = "meetlate-wav-panel";
    panel.tabIndex = -1;
    panel.setAttribute("aria-label", "Meetlate WAV denemesi");
    const heading = document.createElement("h2");
    heading.textContent = "Meetlate WAV denemesi";
    const file = document.createElement("input");
    file.type = "file";
    file.accept = ".wav,audio/wav";
    file.setAttribute("aria-label", "En fazla 15 saniyelik WAV seç");
    const play = makeButton("WAV’ı toplantıya gönder");
    const stop = makeButton("Sesi kes");
    const restore = makeButton("Toplantı mikrofonuna dön");
    const status = document.createElement("p");
    status.setAttribute("role", "status");
    panel.append(heading, file, play, stop, restore, status);
    document.body.append(panel);

    let wav;
    let state = "connecting";
    function render(detail) {
      status.textContent = detail || states[state] ||
        "Panel bağlantısı kurulamadı. Bu sekme eklentiden önce açıldıysa bir kez yenile.";
      file.disabled = state !== "idle";
      play.disabled = state !== "idle" || !wav;
      stop.disabled = state !== "playing" && state !== "starting";
      restore.disabled = state !== "silent";
    }

    file.addEventListener("change", async (event) => {
      if (!event.isTrusted || state !== "idle") return;
      const selected = file.files[0];
      wav = undefined;
      render();
      if (!selected) return;
      try {
        if (selected.size > 2 * 1024 * 1024) throw new Error("En fazla 2 MB boyutunda bir WAV seç.");
        const bytes = await selected.arrayBuffer();
        if (file.files[0] !== selected) return;
        wav = bytes;
        render();
      } catch (error) {
        if (file.files[0] === selected) render(error.message);
      }
    });
    play.addEventListener("click", (event) => {
      if (event.isTrusted && wav && state === "idle") send("play", wav.slice(0));
    });
    stop.addEventListener("click", (event) => { if (event.isTrusted) send("stop"); });
    restore.addEventListener("click", (event) => { if (event.isTrusted) send("restore"); });
    window.addEventListener("message", (event) => {
      const data = event.data;
      if (event.source !== window || event.origin !== location.origin ||
          data?.channel !== "meetlate:wav-status" || !Object.hasOwn(states, data.status) ||
          typeof data.detail !== "string" || data.detail.length > 200) return;
      state = data.status;
      render(data.detail);
    });
    render("Toplantı ses bağlantısı aranıyor…");
    send("status");
    setTimeout(() => { if (state === "connecting") render(); }, 1000);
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
