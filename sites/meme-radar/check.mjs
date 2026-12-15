import assert from "node:assert/strict";
import { webcrypto } from "node:crypto";
import { readFile } from "node:fs/promises";
import { readReport, verifyInstaller } from "./dist/site.js";

const dist = new URL("./dist/", import.meta.url);
const read = (file) => readFile(new URL(file, dist));
const object = async (file) => JSON.parse(await read(file));
const metadata = await object("downloads/windows.json");
const installer = await read("downloads/" + metadata.filename);
const verified = await verifyInstaller([installer], metadata, webcrypto.subtle);
const original = await readFile(new URL("../../release/" + metadata.filename, import.meta.url));
assert.deepEqual(Buffer.from(verified), original);
const changed = Buffer.from(installer);
changed[0] ^= 1;
await assert.rejects(verifyInstaller([changed], metadata, webcrypto.subtle), /fingerprint/);
await assert.rejects(verifyInstaller([installer.subarray(1)], metadata, webcrypto.subtle), /incomplete/);

const demo = await object("assets/demo.json");
assert.equal(readReport(demo).mode, "SIMULATED DATA");
assert.equal(readReport(demo).name, "Cosmic Duckling");
assert.throws(() => readReport({ metrics: {} }), /exported/);
assert.equal(readReport({
  mode: "real", metrics: { top10_pct: { status: "no disponible", value: null } }
}).rows[3][1], "No data");

const html = (await read("index.html")).toString("utf8");
for (const [, file] of html.matchAll(/(?:src|href)="([^"#]+)"/g)) {
  if (/^(?:https?:|mailto:|tel:)/.test(file)) continue;
  assert.ok((await read(file)).length, "Recurso publicado: " + file);
}
assert.ok(html.includes("assets/logo.png"));
assert.ok(html.includes("assets/hero.jpg"));
assert.ok(html.includes("assets/og.jpg"));
assert.ok(html.includes("Download RadarCoin (Portable .ZIP)"));
const mint = await object("mint.json");
assert.equal(typeof mint.mint, "string");
if (mint.mint) assert.match(mint.mint, /^[1-9A-HJ-NP-Za-km-z]{32,44}$/);
assert.ok(html.includes(metadata.sha256));
const htmlEs = (await read("es/index.html")).toString("utf8");
assert.ok(htmlEs.includes("Descargar RadarCoin (ZIP portable)"));
assert.ok(htmlEs.includes("https://radarcoin.app/es/"));
const demoEs = await object("assets/demo-es.json");
assert.equal(readReport(demoEs, "es").mode, "DATOS SIMULADOS");
assert.equal(readReport(demoEs, "es").name, "Patito Cósmico");
assert.equal(readReport(demoEs, "es").rows[1][1], "1.000.000");
assert.ok(html.includes("virustotal.com/gui/file/" + metadata.sha256));
assert.ok(html.includes("virustotal.com/gui/url/8ad13dd25ec693b887d15b082fc420089990dc65a4967d1de474f0a9ce0e00a5"));
assert.ok(html.includes("x.com/harricoinapps"));
assert.ok(html.includes('id="live-address"'));
assert.ok(htmlEs.includes("virustotal.com/gui/file/" + metadata.sha256));
assert.ok(htmlEs.includes(metadata.sha256));
assert.ok(htmlEs.includes("downloads/" + metadata.filename));
assert.ok(!htmlEs.includes("Meme-Radar-Setup"));
console.log("Site verified · identical installer, integrity check, viewer and local resources.");
