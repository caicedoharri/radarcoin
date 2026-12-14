const VISIBLE_METRICS = [
  ["token_program", "Programa"],
  ["supply", "Suministro"],
  ["mint_authority", "Autoridad de emisión"],
  ["top10_pct", "Concentración top 10"]
];
const MAX_REPORT_BYTES = 1024 * 1024;
const MAX_DOWNLOAD_BYTES = 32 * 1024 * 1024;

function isRecord(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function limitedText(value, fallback, limit) {
  if (typeof value !== "string" || !value.trim()) return fallback;
  return value.trim().slice(0, limit);
}

export function readReport(report) {
  if (!isRecord(report) || !["demo", "real"].includes(report.mode) || !isRecord(report.metrics)) {
    throw new Error("Selecciona un JSON exportado por MEME RADAR.");
  }
  const metrics = report.metrics;
  if (!VISIBLE_METRICS.some(([key]) => isRecord(metrics[key]) && "value" in metrics[key])) {
    throw new Error("El archivo carece de métricas de un informe de token.");
  }
  const rows = VISIBLE_METRICS.map(([key, label]) => {
    const metric = metrics[key];
    if (!isRecord(metric) || metric.status === "no disponible") return [label, "Sin datos"];
    if (key === "mint_authority") {
      if (typeof metric.value === "string" && metric.value.trim()) return [label, "Activa"];
      if (metric.value === null && ["verificado", "demo"].includes(metric.status)) {
        return [label, "Sin autoridad activa"];
      }
      return [label, "Sin datos"];
    }
    const value = typeof metric.value === "number" && Number.isFinite(metric.value)
      ? String(metric.value) : limitedText(metric.value, "", 70);
    if (!value) return [label, "Sin datos"];
    return [label, key === "top10_pct" ? value + " %" : value];
  });
  return {
    mode: report.mode === "demo" ? "DATOS SIMULADOS" : "INFORME IMPORTADO",
    name: limitedText(metrics.name?.value, "Informe de Solana", 70),
    explanation: limitedText(report.explanation, "Consulta la fuente y el estado de cada dato en el informe original.", 320),
    rows
  };
}

export async function verifyInstaller(parts, metadata, hash = crypto.subtle) {
  if (!Number.isSafeInteger(metadata.bytes) || metadata.bytes < 1 || metadata.bytes > MAX_DOWNLOAD_BYTES
      || !/^[a-f0-9]{64}$/.test(metadata.sha256)) {
    throw new Error("Los datos de la versión son inválidos.");
  }
  const received = parts.reduce((size, part) => size + part.byteLength, 0);
  if (received !== metadata.bytes) throw new Error("La descarga llegó incompleta. Inténtalo otra vez.");
  const merged = new Uint8Array(received);
  let offset = 0;
  for (const part of parts) {
    merged.set(new Uint8Array(part), offset);
    offset += part.byteLength;
  }
  const digest = new Uint8Array(await hash.digest("SHA-256", merged));
  const hex = Array.from(digest, byte => byte.toString(16).padStart(2, "0")).join("");
  if (hex !== metadata.sha256) throw new Error("La huella del instalador no coincide. Inténtalo otra vez.");
  return merged;
}

function drawReport(report) {
  const view = readReport(report);
  document.querySelector("#report-mode").textContent = view.mode;
  document.querySelector("#report-name").textContent = view.name;
  document.querySelector("#report-reading").textContent = view.explanation;
  const cards = view.rows.map(([label, value]) => {
    const row = document.createElement("div");
    row.className = "metric-box";
    const term = document.createElement("dt");
    term.textContent = label;
    const definition = document.createElement("dd");
    definition.textContent = value;
    if (label === "Autoridad de emisión" && value === "Activa") definition.className = "status-active";
    row.append(term, definition);
    return row;
  });
  document.querySelector("#report-metrics").replaceChildren(...cards);
}

async function readJson(path) {
  const response = await fetch(path, { signal: AbortSignal.timeout(20000) });
  if (!response.ok) throw new Error("El archivo solicitado no está disponible.");
  return response.json();
}

function setupDemo() {
  const hint = document.querySelector("#report-note");
  const picker = document.querySelector("#report-file");
  const loadDemo = async () => {
    try {
      drawReport(await readJson("./assets/demo.json"));
      hint.textContent = "Los valores de la demo son simulados.";
    } catch (error) {
      hint.textContent = error.message;
    }
  };
  document.querySelector("#reset-demo").addEventListener("click", loadDemo);
  picker.addEventListener("change", async () => {
    const file = picker.files[0];
    if (!file) return;
    try {
      if (file.size > MAX_REPORT_BYTES) throw new Error("El visor admite informes de hasta 1 MiB.");
      const report = JSON.parse(await file.text());
      drawReport(report);
      hint.textContent = "Archivo abierto en este navegador. Comprueba los datos en su fuente.";
    } catch (error) {
      hint.textContent = error instanceof SyntaxError ? "El archivo no contiene un JSON válido." : error.message;
    } finally {
      picker.value = "";
    }
  });
  loadDemo();
}

function setupDownload() {
  const button = document.querySelector("#download-button");
  const status = document.querySelector("#download-status");
  button.addEventListener("click", async () => {
    button.disabled = true;
    try {
      if (!crypto.subtle) throw new Error("Abre la página desde HTTPS para verificar el instalador.");
      status.textContent = "Preparando el instalador…";
      const metadata = await readJson("./downloads/windows.json");
      if (!Array.isArray(metadata.parts) || metadata.parts.length !== 2
          || !/^Meme-Radar-Setup-[0-9.]+-x64\.exe$/.test(metadata.filename)) {
        throw new Error("La información del archivo no es válida.");
      }
      const parts = [];
      for (const part of metadata.parts) {
        if (!/^windows-x64-[12]\.bin$/.test(part)) throw new Error("El destino de descarga no es válido.");
        status.textContent = "Descargando archivo " + (parts.length + 1) + " de " + metadata.parts.length + "…";
        const response = await fetch("./downloads/" + part, { signal: AbortSignal.timeout(90000) });
        if (!response.ok) throw new Error("Un archivo del instalador no está disponible.");
        parts.push(await response.arrayBuffer());
      }
      status.textContent = "Comprobando SHA-256…";
      const merged = await verifyInstaller(parts, metadata);
      const url = URL.createObjectURL(new Blob([merged], { type: "application/octet-stream" }));
      const link = document.createElement("a");
      link.href = url;
      link.download = metadata.filename;
      document.body.append(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 60000);
      status.textContent = "SHA-256 verificado. El instalador está listo en tus descargas.";
    } catch (error) {
      status.textContent = error.name === "TimeoutError" ? "Tiempo de descarga agotado. Vuelve a intentarlo." : error.message;
    } finally {
      button.disabled = false;
    }
  });
}

async function setupMint() {
  const field = document.querySelector("#radar-mint");
  const link = document.querySelector("#radar-mint-link");
  if (!field) return;
  try {
    const info = await readJson("./mint.json");
    if (typeof info.mint === "string" && /^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(info.mint)) {
      field.textContent = info.mint;
      if (link && typeof info.pumpfun === "string" && /^https:\/\/pump\.fun\//.test(info.pumpfun)) {
        link.href = info.pumpfun;
        link.hidden = false;
      }
    }
  } catch {
    // La mint todavía no está publicada; el placeholder es el estado correcto.
  }
}

if (typeof document !== "undefined") {
  setupDemo();
  setupDownload();
  setupMint();
}
