const VISIBLE_METRICS = [
  ["token_program", "Program"],
  ["supply", "Supply"],
  ["mint_authority", "Mint authority"],
  ["top10_pct", "Top 10 concentration"]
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
    throw new Error("Select a JSON file exported by MEME RADAR.");
  }
  const metrics = report.metrics;
  if (!VISIBLE_METRICS.some(([key]) => isRecord(metrics[key]) && "value" in metrics[key])) {
    throw new Error("This file has no metrics from a token report.");
  }
  const rows = VISIBLE_METRICS.map(([key, label]) => {
    const metric = metrics[key];
    if (!isRecord(metric) || metric.status === "no disponible") return [label, "No data"];
    if (key === "mint_authority") {
      if (typeof metric.value === "string" && metric.value.trim()) return [label, "Active"];
      if (metric.value === null && ["verificado", "demo"].includes(metric.status)) {
        return [label, "No active authority"];
      }
      return [label, "No data"];
    }
    const rawValue = typeof metric.value === "number" && Number.isFinite(metric.value)
      ? String(metric.value) : limitedText(metric.value, "", 70);
    if (!rawValue) return [label, "No data"];
    const value = key === "supply" && /^-?\d+$/.test(rawValue)
      ? rawValue.replace(/\B(?=(\d{3})+(?!\d))/g, ",") : rawValue;
    return [label, key === "top10_pct" ? value + "%" : value];
  });
  return {
    mode: report.mode === "demo" ? "SIMULATED DATA" : "IMPORTED REPORT",
    name: limitedText(metrics.name?.value, "Solana report", 70),
    explanation: limitedText(report.explanation, "Check the source and status of each data point in the original report.", 320),
    rows
  };
}

export async function verifyInstaller(parts, metadata, hash = crypto.subtle) {
  if (!Number.isSafeInteger(metadata.bytes) || metadata.bytes < 1 || metadata.bytes > MAX_DOWNLOAD_BYTES
      || !/^[a-f0-9]{64}$/.test(metadata.sha256)) {
    throw new Error("Invalid version data.");
  }
  const received = parts.reduce((size, part) => size + part.byteLength, 0);
  if (received !== metadata.bytes) throw new Error("Download arrived incomplete. Please try again.");
  const merged = new Uint8Array(received);
  let offset = 0;
  for (const part of parts) {
    merged.set(new Uint8Array(part), offset);
    offset += part.byteLength;
  }
  const digest = new Uint8Array(await hash.digest("SHA-256", merged));
  const hex = Array.from(digest, byte => byte.toString(16).padStart(2, "0")).join("");
  if (hex !== metadata.sha256) throw new Error("Installer fingerprint does not match. Please try again.");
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
    if (label === "Mint authority" && value === "Active") {
      definition.className = "status-active";
      row.classList.add("active");
    }
    row.append(term, definition);
    return row;
  });
  document.querySelector("#report-metrics").replaceChildren(...cards);
}

async function readJson(path) {
  const response = await fetch(path, { signal: AbortSignal.timeout(20000) });
  if (!response.ok) throw new Error("The requested file is not available.");
  return response.json();
}

function setupDemo() {
  const hint = document.querySelector("#report-note");
  const picker = document.querySelector("#report-file");
  const loadDemo = async () => {
    try {
      drawReport(await readJson("./assets/demo.json"));
      hint.textContent = "Demo values are simulated.";
    } catch (error) {
      hint.textContent = error.message;
    }
  };
  document.querySelector("#reset-demo").addEventListener("click", loadDemo);
  picker.addEventListener("change", async () => {
    const file = picker.files[0];
    if (!file) return;
    try {
      if (file.size > MAX_REPORT_BYTES) throw new Error("The viewer accepts reports up to 1 MiB.");
      const report = JSON.parse(await file.text());
      drawReport(report);
      hint.textContent = "File opened in this browser. Verify the data at its source.";
    } catch (error) {
      hint.textContent = error instanceof SyntaxError ? "This file does not contain valid JSON." : error.message;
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
      if (!crypto.subtle) throw new Error("Open this page over HTTPS to verify the installer.");
      status.textContent = "Preparing the installer…";
      const metadata = await readJson("./downloads/windows.json");
      if (!/^Meme-Radar-Setup-[0-9.]+-x64\.exe$/.test(metadata.filename)) {
        throw new Error("Invalid file information.");
      }
      const response = await fetch("./downloads/" + metadata.filename, { signal: AbortSignal.timeout(90000) });
      if (!response.ok) throw new Error("The installer is not available.");
      const installer = await response.arrayBuffer();
      status.textContent = "Checking SHA-256…";
      const merged = await verifyInstaller([installer], metadata);
      const url = URL.createObjectURL(new Blob([merged], { type: "application/octet-stream" }));
      const link = document.createElement("a");
      link.href = url;
      link.download = metadata.filename;
      document.body.append(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 60000);
      status.textContent = "SHA-256 verified. The installer is ready in your downloads.";
    } catch (error) {
      status.textContent = error.name === "TimeoutError" ? "Download timed out. Please try again." : error.message;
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
      const launch = document.querySelector("#radar-launch");
      if (launch && info.verified_at) launch.textContent = "Pump.fun · on Solana";
      if (link && typeof info.pumpfun === "string" && /^https:\/\/pump\.fun\//.test(info.pumpfun)) {
        link.href = info.pumpfun;
        link.hidden = false;
      }
    }
  } catch {
    // The mint is not published yet; the placeholder is the correct state.
  }
}

if (typeof document !== "undefined") {
  setupDemo();
  setupDownload();
  setupMint();
}
