import { writeFileSync, readFileSync } from "node:fs";
import { esperarCodigo } from "./codigo.mjs";
const SP = process.env.QA_SP; const a = `${SP}/codigo-teste.txt`;
writeFileSync(a, "111111");            // código velho, gravado antes
await new Promise((r) => setTimeout(r, 2500));
const t0 = Date.now();
setTimeout(() => writeFileSync(a, "654321\n"), 3000);   // código novo chega depois
const c = await esperarCodigo(a, 20, t0);
console.log("lido:", c, "| esperado 654321 (o 111111 velho foi ignorado) | arquivo depois:", JSON.stringify(readFileSync(a, "utf8")));
writeFileSync(a, "saida com aviso\n283746\n");  // saída com aviso e código na última linha
console.log("com aviso:", await esperarCodigo(a, 5, Date.now()));
