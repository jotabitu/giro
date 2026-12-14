// Espera um código de 6 dígitos num arquivo. Só vale arquivo gravado depois do início da espera (ignora código velho que ficou lá).
import { readFileSync, existsSync, statSync, writeFileSync } from "node:fs";
export async function esperarCodigo(arquivo, maxSeg = 1200, inicio = Date.now()) {
  for (let i = 0; i < maxSeg; i++) {
    if (existsSync(arquivo) && statSync(arquivo).mtimeMs >= inicio - 1500) {
      const s = readFileSync(arquivo, "utf8").trim().split(/\s+/).pop();
      if (/^\d{6}$/.test(s)) { writeFileSync(arquivo, ""); return s; }
    }
    await new Promise((r) => setTimeout(r, 1000));
  }
  return "";
}
