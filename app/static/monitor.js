const monitor = document.querySelector("#balance-monitor");
const walletChoice = document.querySelector("#monitor-wallet");
const toggle = monitor.querySelector("button");
const status = document.querySelector("#monitor-status");
const changes = document.querySelector("#monitor-changes");
let controller;

function stop(message) {
  controller?.abort();
  controller = undefined;
  toggle.textContent = "Iniciar alertas";
  walletChoice.disabled = false;
  status.textContent = message;
}

async function pollBalance(body, signal) {
  try {
    const response = await fetch(monitor.action, {
      method: "POST",
      headers: { Accept: "application/json" },
      body,
      signal,
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "No se pudo actualizar la billetera.");
    status.textContent = `Última lectura ${data.taken_at} · ${data.status}`;
    const net = data.changes.tokens.map(change => `${change.mint.slice(0, 8)}… ${change.positive ? "+" : ""}${change.amount}`);
    if (data.changes.sol && data.changes.sol !== "0") net.unshift(`${data.changes.sol} SOL`);
    if (net.length) {
      const entries = net.map(text => {
        const row = document.createElement("li");
        row.textContent = text;
        return row;
      });
      changes.replaceChildren(...entries);
    }
    if (!signal.aborted) {
      window.setTimeout(() => {
        if (!signal.aborted) pollBalance(body, signal);
      }, 60000);
    }
  } catch (error) {
    if (!signal.aborted) stop(error.message);
  }
}

monitor.addEventListener("submit", event => {
  event.preventDefault();
  if (controller) {
    stop("Alertas pausadas.");
    return;
  }
  const body = new FormData(monitor);
  changes.replaceChildren();
  controller = new AbortController();
  toggle.textContent = "Pausar alertas";
  walletChoice.disabled = true;
  status.textContent = "Consultando la billetera…";
  pollBalance(body, controller.signal);
});
