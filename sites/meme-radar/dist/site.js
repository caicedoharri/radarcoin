const TEXT = {
  en: {
    program: "Program", supply: "Supply", mintAuthority: "Mint authority", top10: "Top 10 concentration",
    selectJson: "Select a JSON file exported by RADARCOIN.",
    noMetrics: "This file has no metrics from a token report.",
    noData: "No data", active: "Active", noAuthority: "No active authority",
    simulated: "SIMULATED DATA", imported: "IMPORTED REPORT", solanaReport: "Solana report",
    fallbackExplanation: "Check the source and status of each data point in the original report.",
    invalidVersion: "Invalid version data.",
    incomplete: "Download arrived incomplete. Please try again.",
    fingerprint: "Installer fingerprint does not match. Please try again.",
    requestedUnavailable: "The requested file is not available.",
    demoSimulated: "Demo values are simulated.",
    viewerLimit: "The viewer accepts reports up to 1 MiB.",
    fileOpened: "File opened in this browser. Verify the data at its source.",
    invalidJson: "This file does not contain valid JSON.",
    httpsRequired: "Open this page over HTTPS to verify the installer.",
    preparing: "Preparing the installer…",
    invalidFileInfo: "Invalid file information.",
    installerUnavailable: "The installer is not available.",
    checking: "Checking SHA-256…",
    verifiedReady: "SHA-256 verified. The installer is ready in your downloads.",
    timeout: "Download timed out. Please try again.",
    onSolana: "Pump.fun · on Solana",
    demoMintText: "DucklingAFD3v...f6bb3c",
    liveData: "LIVE DATA",
    liveInvalid: "Enter a valid Solana address (base58, 32-44 characters).",
    liveReading: "Reading public Solana data…",
    liveDone: "Live public data · Read-only · No wallet connected",
    notFound: "No account found at that address.",
    unsupported: "That address is neither a mint nor a wallet. Paste a mint or wallet address.",
    rpcError: "The public Solana RPC is not available right now. Try again later.",
    liveMintNote: "Live public data from the Solana network (read-only). Concentration is a gross estimate from the largest token accounts.",
    liveWalletNote: "Live public data from the Solana network (read-only). Balances are public on-chain account data.",
    solBalance: "SOL balance", tokenAccounts: "Token accounts", accountType: "Account type", walletWord: "Wallet",
    decimal: ".",
    separator: ","
  },
  es: {
    program: "Programa", supply: "Suministro", mintAuthority: "Autoridad de emisión", top10: "Concentración top 10",
    selectJson: "Selecciona un JSON exportado por RADARCOIN.",
    noMetrics: "El archivo carece de métricas de un informe de token.",
    noData: "Sin datos", active: "Activa", noAuthority: "Sin autoridad activa",
    simulated: "DATOS SIMULADOS", imported: "INFORME IMPORTADO", solanaReport: "Informe de Solana",
    fallbackExplanation: "Consulta la fuente y el estado de cada dato en el informe original.",
    invalidVersion: "Los datos de la versión son inválidos.",
    incomplete: "La descarga llegó incompleta. Inténtalo otra vez.",
    fingerprint: "La huella del instalador no coincide. Inténtalo otra vez.",
    requestedUnavailable: "El archivo solicitado no está disponible.",
    demoSimulated: "Los valores de la demo son simulados.",
    viewerLimit: "El visor admite informes de hasta 1 MiB.",
    fileOpened: "Archivo abierto en este navegador. Comprueba los datos en su fuente.",
    invalidJson: "El archivo no contiene un JSON válido.",
    httpsRequired: "Abre la página desde HTTPS para verificar el instalador.",
    preparing: "Preparando el instalador…",
    invalidFileInfo: "La información del archivo no es válida.",
    installerUnavailable: "El instalador no está disponible.",
    checking: "Comprobando SHA-256…",
    verifiedReady: "SHA-256 verificado. El instalador está listo en tus descargas.",
    timeout: "Tiempo de descarga agotado. Vuelve a intentarlo.",
    onSolana: "Pump.fun · en Solana",
    demoMintText: "PatitoAFD3v...f6bb3c",
    liveData: "DATOS EN VIVO",
    liveInvalid: "Introduce una dirección de Solana válida (base58, 32-44 caracteres).",
    liveReading: "Leyendo datos públicos de Solana…",
    liveDone: "Datos públicos en vivo · Solo lectura · Sin wallet conectada",
    notFound: "No se encontró ninguna cuenta en esa dirección.",
    unsupported: "Esa dirección no es ni un mint ni una billetera. Pega una dirección mint o de wallet.",
    rpcError: "El RPC público de Solana no está disponible ahora. Inténtalo más tarde.",
    liveMintNote: "Datos públicos en vivo de la red de Solana (solo lectura). La concentración es una estimación bruta a partir de las cuentas de token más grandes.",
    liveWalletNote: "Datos públicos en vivo de la red de Solana (solo lectura). Los saldos son datos públicos de la cuenta en cadena.",
    solBalance: "Saldo SOL", tokenAccounts: "Cuentas de token", accountType: "Tipo de cuenta", walletWord: "Billetera",
    decimal: ",",
    separator: "."
  }
};
const VISIBLE_KEYS = ["token_program", "supply", "mint_authority", "top10_pct"];
const MAX_REPORT_BYTES = 1024 * 1024;
const MAX_DOWNLOAD_BYTES = 32 * 1024 * 1024;
const SITE_BASE = new URL(".", import.meta.url);

function pageLang() {
  return typeof document !== "undefined" && document.documentElement.lang === "es" ? "es" : "en";
}

function isRecord(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function limitedText(value, fallback, limit) {
  if (typeof value !== "string" || !value.trim()) return fallback;
  return value.trim().slice(0, limit);
}

export function readReport(report, lang = "en") {
  const texts = TEXT[lang] || TEXT.en;
  const labels = {
    token_program: texts.program,
    supply: texts.supply,
    mint_authority: texts.mintAuthority,
    top10_pct: texts.top10
  };
  if (!isRecord(report) || !["demo", "real"].includes(report.mode) || !isRecord(report.metrics)) {
    throw new Error(texts.selectJson);
  }
  const metrics = report.metrics;
  if (!VISIBLE_KEYS.some((key) => isRecord(metrics[key]) && "value" in metrics[key])) {
    throw new Error(texts.noMetrics);
  }
  const rows = VISIBLE_KEYS.map((key) => {
    const label = labels[key];
    const metric = metrics[key];
    if (!isRecord(metric) || metric.status === "no disponible") return [label, texts.noData];
    if (key === "mint_authority") {
      if (typeof metric.value === "string" && metric.value.trim()) return [label, texts.active];
      if (metric.value === null && ["verificado", "demo"].includes(metric.status)) {
        return [label, texts.noAuthority];
      }
      return [label, texts.noData];
    }
    const rawValue = typeof metric.value === "number" && Number.isFinite(metric.value)
      ? String(metric.value) : limitedText(metric.value, "", 70);
    if (!rawValue) return [label, texts.noData];
    const value = key === "supply" && /^-?\d+$/.test(rawValue)
      ? rawValue.replace(/\B(?=(\d{3})+(?!\d))/g, texts.separator) : rawValue;
    return [label, key === "top10_pct" ? value + "%" : value];
  });
  return {
    mintText: typeof report.mint === "string" && /^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(report.mint)
      ? report.mint.slice(0, 6) + "..." + report.mint.slice(-6) : null,
    mode: report.mode === "demo" ? texts.simulated : texts.imported,
    name: limitedText(metrics.name?.value, texts.solanaReport, 70),
    explanation: limitedText(report.explanation, texts.fallbackExplanation, 320),
    rows
  };
}

export async function verifyInstaller(parts, metadata, hash = crypto.subtle, lang = "en") {
  const texts = TEXT[lang] || TEXT.en;
  if (!Number.isSafeInteger(metadata.bytes) || metadata.bytes < 1 || metadata.bytes > MAX_DOWNLOAD_BYTES
      || !/^[a-f0-9]{64}$/.test(metadata.sha256)) {
    throw new Error(texts.invalidVersion);
  }
  const received = parts.reduce((size, part) => size + part.byteLength, 0);
  if (received !== metadata.bytes) throw new Error(texts.incomplete);
  const merged = new Uint8Array(received);
  let offset = 0;
  for (const part of parts) {
    merged.set(new Uint8Array(part), offset);
    offset += part.byteLength;
  }
  const digest = new Uint8Array(await hash.digest("SHA-256", merged));
  const hex = Array.from(digest, byte => byte.toString(16).padStart(2, "0")).join("");
  if (hex !== metadata.sha256) throw new Error(texts.fingerprint);
  return merged;
}

function drawView(view) {
  const lang = pageLang();
  const texts = TEXT[lang];
  document.querySelector("#report-mode").textContent = view.mode;
  document.querySelector("#report-name").textContent = view.name;
  const mintLine = document.querySelector(".report-mint");
  const mintLabel = view.mintText || (view.mode === texts.simulated ? texts.demoMintText : null);
  if (mintLine && mintLabel && mintLine.firstChild) mintLine.firstChild.nodeValue = mintLabel + " ";
  document.querySelector("#report-reading").textContent = view.explanation;
  const cards = view.rows.map(([label, value]) => {
    const row = document.createElement("div");
    row.className = "metric-box";
    const term = document.createElement("dt");
    term.textContent = label;
    const definition = document.createElement("dd");
    definition.textContent = value;
    if (label === texts.mintAuthority && value === texts.active) {
      definition.className = "status-active";
      row.classList.add("active");
    }
    row.append(term, definition);
    return row;
  });
  document.querySelector("#report-metrics").replaceChildren(...cards);
}

function drawReport(report) {
  drawView(readReport(report, pageLang()));
}

const SOLANA_RPCS = ["https://solana-rpc.publicnode.com", "https://api.mainnet-beta.solana.com"];
const TOKEN_PROGRAM_ID = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA";
const TOKEN_2022_ID = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb";
const SYSTEM_PROGRAM_ID = "11111111111111111111111111111111";

async function rpcCall(method, params) {
  for (const endpoint of SOLANA_RPCS) {
    try {
      const response = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ jsonrpc: "2.0", id: 1, method, params }),
        signal: AbortSignal.timeout(20000)
      });
      const payload = await response.json().catch(() => null);
      if (response.ok && payload && !payload.error) return payload.result;
    } catch {
      // Try the next public endpoint.
    }
  }
  throw new Error("rpc");
}

function formatUiAmount(raw, decimals, separator, decimalPoint) {
  const digits = String(raw).replace(/^0+(?=\d)/, "").padStart(decimals + 1, "0");
  const integer = decimals ? digits.slice(0, -decimals) : digits;
  const fraction = decimals ? digits.slice(-decimals).replace(/0+$/, "") : "";
  const grouped = integer.replace(/\B(?=(\d{3})+(?!\d))/g, separator);
  return fraction ? grouped + decimalPoint + fraction : grouped;
}

async function lookupLive(address, lang) {
  const texts = TEXT[lang];
  const info = await rpcCall("getAccountInfo", [address, { encoding: "jsonParsed" }]);
  if (!info || !info.value) throw new Error(texts.notFound);
  const owner = info.value.owner;
  const parsed = info.value.data && info.value.data.parsed ? info.value.data.parsed : null;
  const short = address.slice(0, 6) + "..." + address.slice(-6);
  if ((owner === TOKEN_PROGRAM_ID || owner === TOKEN_2022_ID) && parsed && parsed.type === "mint") {
    const mintInfo = parsed.info;
    const total = Number(mintInfo.supply) / 10 ** mintInfo.decimals;
    let top10 = texts.noData;
    try {
      const largest = await rpcCall("getTokenLargestAccounts", [address]);
      const sum = largest.value.slice(0, 10).reduce((acc, entry) => acc + (entry.uiAmount || 0), 0);
      if (total > 0) top10 = (sum / total * 100).toFixed(1) + "%";
    } catch {
      top10 = texts.noData;
    }
    if (top10 === texts.noData) {
      try {
        const entries = await rpcCall("getProgramAccounts",
          [owner, { encoding: "jsonParsed", filters: [{ memcmp: { offset: 0, bytes: address } }] }]);
        const list = Array.isArray(entries) ? entries : entries?.value;
        if (Array.isArray(list) && list.length > 0 && list.length <= 5000) {
          const byOwner = new Map();
          for (const entry of list) {
            const holderInfo = entry?.account?.data?.parsed?.info;
            if (!holderInfo || holderInfo.mint !== address) continue;
            const amount = BigInt(holderInfo.tokenAmount?.amount || "0");
            byOwner.set(holderInfo.owner, (byOwner.get(holderInfo.owner) || 0n) + amount);
          }
          const topAmounts = [...byOwner.values()].sort((a, b) => (a > b ? -1 : 1)).slice(0, 10);
          const supplyRaw = BigInt(mintInfo.supply);
          if (topAmounts.length && supplyRaw > 0n) {
            top10 = (Number(topAmounts.reduce((acc, v) => acc + v, 0n)) / Number(supplyRaw) * 100).toFixed(1) + "%";
          }
        }
      } catch {
        top10 = texts.noData;
      }
    }
    return {
      mintText: short,
      mode: texts.liveData,
      name: short,
      explanation: texts.liveMintNote,
      rows: [
        [texts.program, owner === TOKEN_2022_ID ? "Token-2022" : "SPL Token"],
        [texts.supply, formatUiAmount(mintInfo.supply, mintInfo.decimals, texts.separator, texts.decimal)],
        [texts.mintAuthority, mintInfo.mintAuthority ? texts.active : texts.noAuthority],
        [texts.top10, top10]
      ]
    };
  }
  if (owner === SYSTEM_PROGRAM_ID) {
    let tokenCount = texts.noData;
    try {
      let totalAccounts = 0;
      for (const programId of [TOKEN_PROGRAM_ID, TOKEN_2022_ID]) {
        const accounts = await rpcCall("getTokenAccountsByOwner",
          [address, { programId }, { encoding: "jsonParsed" }]);
        totalAccounts += accounts.value.length;
      }
      tokenCount = String(totalAccounts);
    } catch {
      tokenCount = texts.noData;
    }
    const sol = formatUiAmount(String(info.value.lamports), 9, texts.separator, texts.decimal);
    return {
      mintText: short,
      mode: texts.liveData,
      name: short,
      explanation: texts.liveWalletNote,
      rows: [
        [texts.solBalance, sol + " SOL"],
        [texts.tokenAccounts, tokenCount],
        [texts.accountType, texts.walletWord],
        [texts.program, "Solana"]
      ]
    };
  }
  throw new Error(texts.unsupported);
}

function setupLive() {
  const lang = pageLang();
  const texts = TEXT[lang];
  const input = document.querySelector("#live-address");
  const button = document.querySelector("#live-check-button");
  const hint = document.querySelector("#report-note");
  if (!input || !button || !hint) return;
  const run = async () => {
    const address = input.value.trim();
    if (!/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(address)) {
      hint.textContent = texts.liveInvalid;
      input.focus();
      return;
    }
    button.disabled = true;
    hint.textContent = texts.liveReading;
    try {
      drawView(await lookupLive(address, lang));
      hint.textContent = texts.liveDone;
    } catch (error) {
      hint.textContent = error.message === "rpc" || error.name === "TimeoutError"
        ? texts.rpcError : error.message;
    } finally {
      button.disabled = false;
    }
  };
  button.addEventListener("click", run);
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter") run();
  });
}

async function readJson(path) {
  const lang = pageLang();
  const response = await fetch(new URL(path, SITE_BASE), { signal: AbortSignal.timeout(20000) });
  if (!response.ok) throw new Error(TEXT[lang].requestedUnavailable);
  return response.json();
}

function setupDemo() {
  const lang = pageLang();
  const texts = TEXT[lang];
  const hint = document.querySelector("#report-note");
  const picker = document.querySelector("#report-file");
  const loadDemo = async () => {
    try {
      drawReport(await readJson(lang === "es" ? "assets/demo-es.json" : "assets/demo.json"));
      hint.textContent = texts.demoSimulated;
    } catch (error) {
      hint.textContent = error.message;
    }
  };
  document.querySelector("#reset-demo").addEventListener("click", loadDemo);
  picker.addEventListener("change", async () => {
    const file = picker.files[0];
    if (!file) return;
    try {
      if (file.size > MAX_REPORT_BYTES) throw new Error(texts.viewerLimit);
      const report = JSON.parse(await file.text());
      drawReport(report);
      hint.textContent = texts.fileOpened;
    } catch (error) {
      hint.textContent = error instanceof SyntaxError ? texts.invalidJson : error.message;
    } finally {
      picker.value = "";
    }
  });
  loadDemo();
}

function setupDownload() {
  const lang = pageLang();
  const texts = TEXT[lang];
  const button = document.querySelector("#download-button");
  const status = document.querySelector("#download-status");
  button.addEventListener("click", async () => {
    button.disabled = true;
    try {
      if (!crypto.subtle) throw new Error(texts.httpsRequired);
      status.textContent = texts.preparing;
      const metadata = await readJson("downloads/windows.json");
      if (!/^RadarCoin-Portable\.zip$/.test(metadata.filename)) {
        throw new Error(texts.invalidFileInfo);
      }
      const response = await fetch(new URL("downloads/" + metadata.filename, SITE_BASE),
        { signal: AbortSignal.timeout(90000) });
      if (!response.ok) throw new Error(texts.installerUnavailable);
      const installer = await response.arrayBuffer();
      status.textContent = texts.checking;
      const merged = await verifyInstaller([installer], metadata, crypto.subtle, lang);
      const url = URL.createObjectURL(new Blob([merged], { type: "application/octet-stream" }));
      const link = document.createElement("a");
      link.href = url;
      link.download = metadata.filename;
      document.body.append(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 60000);
      status.textContent = texts.verifiedReady;
    } catch (error) {
      status.textContent = error.name === "TimeoutError" ? texts.timeout : error.message;
    } finally {
      button.disabled = false;
    }
  });
}

async function setupMint() {
  const lang = pageLang();
  const field = document.querySelector("#radar-mint");
  const link = document.querySelector("#radar-mint-link");
  if (!field) return;
  try {
    const info = await readJson("mint.json");
    if (typeof info.mint === "string" && /^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(info.mint)) {
      field.textContent = info.mint;
      const launch = document.querySelector("#radar-launch");
      if (launch && info.verified_at) launch.textContent = TEXT[lang].onSolana;
      if (link && typeof info.pumpfun === "string" && /^https:\/\/pump\.fun\//.test(info.pumpfun)) {
        link.href = info.pumpfun;
        link.hidden = false;
      }
    }
  } catch {
    // The mint is not published yet; the placeholder is the correct state.
  }
}

async function setupGithubLink() {
  const row = document.querySelector("#github-download-row");
  const link = document.querySelector("#github-release-link");
  if (!row || !link) return;
  try {
    const info = await readJson("github.json");
    if (typeof info.releasesUrl === "string"
        && /^https:\/\/github\.com\/[^/]+\/[^/]+\/releases\//.test(info.releasesUrl)) {
      link.href = info.releasesUrl;
      row.hidden = false;
    }
  } catch {
    // No GitHub mirror configured; the Cloudflare download remains available.
  }
}

if (typeof document !== "undefined") {
  setupDemo();
  setupLive();
  setupDownload();
  setupMint();
  setupGithubLink();
}
