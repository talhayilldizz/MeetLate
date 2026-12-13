const button = document.querySelector("#meet");
const status = document.querySelector("#status");

button.addEventListener("click", async () => {
  button.disabled = true;
  status.textContent = "";
  button.textContent = "Panel açılıyor…";
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    const opened = await chrome.tabs.sendMessage(tab.id, { type: "meetlate:open-panel" }, { frameId: 0 });
    if (opened !== true) throw new Error();
    window.close();
  } catch {
    status.textContent = "Bir Google Meet toplantı sekmesine geç. Sekme eklentiden önce açıldıysa bir kez yenile.";
    button.textContent = "Meet panelini aç";
    button.disabled = false;
  }
});
