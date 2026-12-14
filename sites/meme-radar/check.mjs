import assert from "node:assert/strict";
import { webcrypto } from "node:crypto";
import { readFile } from "node:fs/promises";
import { readReport, verifyInstaller } from "./dist/site.js";

const dist = new URL("./dist/", import.meta.url);
const read = (file) => readFile(new URL(file, dist));
const object = async (file) => JSON.parse(await read(file));
const metadata = await object("downloads/windows.json");
const parts = await Promise.all(metadata.parts.map((file) => read("downloads/" + file)));
const verified = await verifyInstaller(parts, metadata, webcrypto.subtle);
const original = await readFile(new URL("../../release/" + metadata.filename, import.meta.url));
assert.deepEqual(Buffer.from(verified), original);
const changed = Buffer.from(parts[0]);
changed[0] ^= 1;
await assert.rejects(verifyInstaller([changed, parts[1]], metadata, webcrypto.subtle), /huella/);
await assert.rejects(verifyInstaller([parts[0]], metadata, webcrypto.subtle), /incompleta/);

const demo = await object("assets/demo.json");
assert.equal(readReport(demo).mode, "DATOS SIMULADOS");
assert.equal(readReport(demo).name, "Patito Cósmico");
assert.throws(() => readReport({ metrics: {} }), /JSON exportado/);
assert.equal(readReport({
  mode: "real", metrics: { top10_pct: { status: "no disponible", value: null } }
}).rows[3][1], "Sin datos");

const html = (await read("index.html")).toString("utf8");
for (const [, file] of html.matchAll(/(?:src|href)="([^"#]+)"/g)) {
  if (/^(?:https?:|mailto:|tel:)/.test(file)) continue;
  assert.ok((await read(file)).length, "Recurso publicado: " + file);
}
assert.ok(html.includes("assets/logo.png"));
assert.ok(html.includes("assets/hero.jpg"));
assert.ok(html.includes("assets/og.jpg"));
assert.ok(html.includes("Descargar instalador .EXE"));
const mint = await object("mint.json");
assert.equal(typeof mint.mint, "string");
if (mint.mint) assert.match(mint.mint, /^[1-9A-HJ-NP-Za-km-z]{32,44}$/);
assert.ok(html.includes(metadata.sha256));
console.log("Sitio verificado · instalador idéntico, comprobación de integridad, visor y recursos locales.");
