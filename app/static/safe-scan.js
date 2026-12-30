const scanner = document.querySelector("#safe-scan");
const scanButton = scanner.querySelector("button");
const scanStatus = scanner.querySelector('[role="status"]');
const scanResults = scanner.querySelector("#safe-scan-results");
const scanNotes = scanResults.querySelector("ul");
const scanTable = scanResults.querySelector(".table-wrap");
const scanRows = scanTable.querySelector("tbody");

const money = new Intl.NumberFormat("es", {
  style: "currency", currency: "USD", currencyDisplay: "code", maximumFractionDigits: 0,
});
const number = new Intl.NumberFormat("es", { maximumFractionDigits: 2 });
const percent = new Intl.NumberFormat("es", { style: "percent", maximumFractionDigits: 4 });
const timestamp = new Intl.DateTimeFormat("es", {
  dateStyle: "medium", timeStyle: "short", timeZone: "UTC",
});

function scanLink(label, url, origin) {
  if (!url) return null;
  const link = document.createElement("a");
  link.href = url;
  if (link.origin !== origin) return null;
  link.className = "inline-link";
  link.textContent = label;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  return link;
}

function scanRow(token) {
  const row = document.createElement("tr");
  const identity = document.createElement("th");
  identity.scope = "row";
  identity.textContent = token.symbol || token.name || token.mint;
  identity.title = token.mint;
  if (token.symbol && token.name && token.name !== token.symbol) {
    const name = document.createElement("small");
    name.className = "muted";
    name.textContent = token.name;
    identity.append(name);
  }
  row.append(identity);
  for (const value of [
    number.format(token.score),
    money.format(token.liq),
    money.format(token.mcap),
    percent.format(token.top10_pct / 100),
    percent.format(token.lp_locked_pct / 100),
    percent.format(token.insiders_pct / 100),
  ]) {
    row.insertCell().textContent = value;
  }
  const links = row.insertCell();
  for (const link of [
    scanLink("GMGN", token.gmgn_url, "https://gmgn.ai"),
    scanLink("Solscan", token.solscan_url, "https://solscan.io"),
  ]) {
    if (link) links.append(link);
  }
  return row;
}

scanButton.addEventListener("click", async () => {
  scanButton.disabled = true;
  scanStatus.classList.remove("error");
  scanStatus.textContent = "Consultando las fuentes públicas. La búsqueda ampliada puede tardar varios minutos…";
  scanResults.setAttribute("aria-busy", "true");
  scanNotes.hidden = true;
  scanTable.hidden = true;
  scanNotes.replaceChildren();
  scanRows.replaceChildren();
  try {
    const response = await fetch(scanner.dataset.scanUrl, { headers: { Accept: "application/json" } });
    const report = await response.json();
    for (const warning of report.warnings) {
      const note = document.createElement("li");
      note.textContent = warning;
      scanNotes.append(note);
    }
    if (!response.ok) {
      scanStatus.classList.add("error");
      scanStatus.textContent = "El escaneo no pudo verificar candidatos en este momento.";
      return;
    }
    scanRows.replaceChildren(...report.tokens.map(scanRow));
    const count = report.tokens.length;
    const summary = count === 0
      ? "Ningún token verificado cumplió todos los filtros."
      : `${count} ${count === 1 ? "token cumple" : "tokens cumplen"} todos los filtros.`;
    const scannedAt = new Date(report.scanned_at);
    const timeLabel = report.scanned_at && Number.isFinite(scannedAt.getTime())
      ? ` · ${timestamp.format(scannedAt)} UTC` : "";
    scanStatus.textContent = summary + timeLabel;
    scanTable.hidden = count === 0;
  } catch {
    scanStatus.classList.add("error");
    scanStatus.textContent = "No se pudo completar el escaneo. Vuelve a intentarlo.";
  } finally {
    scanNotes.hidden = !scanNotes.childElementCount;
    scanResults.setAttribute("aria-busy", "false");
    scanButton.disabled = false;
  }
});

scanButton.disabled = false;
