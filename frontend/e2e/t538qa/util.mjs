import { createHmac } from "node:crypto";
import { execSync } from "node:child_process";
import { createRequire } from "node:module";
const require = createRequire("C:/Users/bituj/Documents/giro-qa/frontend/package.json");
export const sharp = require("sharp");
const A = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
export function totp(secretB32, t = Date.now()) {
  let bits = "";
  for (const ch of secretB32.replace(/=+$/, "").toUpperCase()) bits += A.indexOf(ch).toString(2).padStart(5, "0");
  const bytes = Buffer.from(bits.match(/.{8}/g).map((b) => parseInt(b, 2)));
  const ctr = Buffer.alloc(8);
  ctr.writeBigUInt64BE(BigInt(Math.floor(t / 30000)));
  const h = createHmac("sha1", bytes).update(ctr).digest();
  const o = h[h.length - 1] & 15;
  const n = ((h[o] & 0x7f) << 24) | (h[o + 1] << 16) | (h[o + 2] << 8) | h[o + 3];
  return String(n % 1000000).padStart(6, "0");
}
export function logs(desde = "3m") {
  return execSync(`docker logs --since ${desde} giro-worker-1 2>&1`, { maxBuffer: 50e6 }).toString("utf8");
}
export function multipart(campo, nome, tipo, buf) {
  const b = "----qa" + Math.random().toString(16).slice(2);
  const corpo = Buffer.concat([
    Buffer.from(`--${b}\r\nContent-Disposition: form-data; name="${campo}"; filename="${nome}"\r\nContent-Type: ${tipo}\r\n\r\n`),
    buf,
    Buffer.from(`\r\n--${b}--\r\n`),
  ]);
  return { raw: corpo, headers: { "Content-Type": `multipart/form-data; boundary=${b}` } };
}
