const BASE58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";

function encodeBase58(input) {
  const bytes = Uint8Array.from(input);
  let zeroes = 0;
  while (zeroes < bytes.length && bytes[zeroes] === 0) zeroes += 1;
  const digits = [0];
  for (const byte of bytes) {
    let carry = byte;
    for (let index = 0; index < digits.length; index += 1) {
      carry += digits[index] << 8;
      digits[index] = carry % 58;
      carry = Math.floor(carry / 58);
    }
    while (carry > 0) {
      digits.push(carry % 58);
      carry = Math.floor(carry / 58);
    }
  }
  let output = "1".repeat(zeroes);
  for (let index = digits.length - 1; index >= 0; index -= 1) output += BASE58[digits[index]];
  return output;
}

function walletProvider() {
  if (window.phantom?.solana?.isPhantom) return window.phantom.solana;
  if (window.solflare?.isSolflare) return window.solflare;
  if (window.solana) return window.solana;
  return null;
}

async function postJson(url, csrf, payload) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
    body: JSON.stringify(payload),
  });
  let data = {};
  try {
    data = await response.json();
  } catch {
    data = {};
  }
  if (!response.ok) throw new Error(data.error || "No se pudo completar la verificación.");
  return data;
}

async function connectWallet() {
  const config = document.querySelector("#access-config");
  const button = document.querySelector("#connect-wallet");
  const status = document.querySelector("#wallet-status");
  if (!config || !button || !status) return;
  const provider = walletProvider();
  if (!provider) {
    status.textContent = "No se detectó una wallet de Solana. Instala Phantom o Solflare y recarga la página.";
    return;
  }

  button.disabled = true;
  status.className = "wallet-status";
  status.textContent = "Abriendo la wallet…";
  try {
    const connection = await provider.connect();
    const publicKey = connection?.publicKey || provider.publicKey;
    if (!publicKey) throw new Error("La wallet no devolvió una dirección pública.");
    const wallet = publicKey.toString();

    status.textContent = "Solicitando el reto de acceso…";
    const challenge = await postJson(config.dataset.challengeUrl, config.dataset.csrf, { wallet });

    status.textContent = "Firma el mensaje en tu wallet. No es una transacción.";
    const signed = await provider.signMessage(new TextEncoder().encode(challenge.message), "utf8");
    const rawSignature = signed?.signature || signed;
    const signature = typeof rawSignature === "string" ? rawSignature : encodeBase58(rawSignature);
    if (!signature || signature.length < 80) throw new Error("La wallet no devolvió una firma válida.");

    status.textContent = "Comprobando el saldo de $RADAR…";
    const verified = await postJson(config.dataset.verifyUrl, config.dataset.csrf, { wallet, signature });
    status.className = "wallet-status ok";
    status.textContent = verified.subscription
      ? "Billetera verificada. Puedes gestionar tu acceso con USDC."
      : `Saldo verificado: ${verified.balance} $RADAR.`;
    window.setTimeout(() => window.location.reload(), 700);
  } catch (error) {
    const message = String(error?.message || error);
    status.className = "wallet-status error";
    status.textContent = /reject|cancel|denied/i.test(message)
      ? "Has cancelado la firma en la wallet. Puedes volver a intentarlo."
      : message;
    button.disabled = false;
  }
}

if (typeof document !== "undefined") {
  const button = document.querySelector("#connect-wallet");
  if (button) button.addEventListener("click", connectWallet);
}
