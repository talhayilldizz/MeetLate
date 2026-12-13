const button = document.querySelector("#meet");
const status = document.querySelector("#status");

button.addEventListener("click", async () => {
  button.disabled = true;
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    const opened = await chrome.tabs.sendMessage(tab.id, { type: "meetlate:open-panel" }, { frameId: 0 });
    if (opened !== true) throw new Error();
    window.close();
  } catch {
    status.textContent = "Google Meet toplantı sekmesini aç. Sekme eklentiden önce açıldıysa bir kez yenile.";
    button.disabled = false;
  }
});
