// Entra com as 4 pessoas e muda a chave de aviso da Paula: node chave.mjs <grupo> <true|false>
import { Cli, carregar, salvar, check, fim, SP, EMAILS } from "./lib.mjs";
const [grupo, lig] = process.argv.slice(2); const quem = Object.keys(EMAILS); const c = {};
for (const q of quem) c[q] = new Cli(q);
await Promise.all(quem.map((q) => c[q].entrar(`${SP}/codigo-${q}.txt`)));
salvar(c);
const r = await c.paula.patch("/api/plataforma/auth/eu/avisos/", { grupo, ligado: lig === "true" });
const item = (r.json?.resultados ?? []).find((x) => x.grupo === grupo);
check("CA-539-09", `mudar a chave ${grupo} da Paula vale na hora`, r.status === 200 && item?.ligado === (lig === "true"), `${r.status} ${JSON.stringify(item)}`);
console.log("CHAVE", r.status, JSON.stringify(r.json).slice(0, 300));
