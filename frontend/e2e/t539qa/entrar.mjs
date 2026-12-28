// Novo login (com código de 2 etapas) das pessoas passadas como argumento; grava as sessões no estado.
import { Cli, carregar, salvar, SP } from "./lib.mjs";
const quem = process.argv.slice(2); const st = carregar(); const c = {};
for (const q of Object.keys(st)) { c[q] = new Cli(q); Object.assign(c[q], st[q]); }
for (const q of quem) c[q] = new Cli(q);
await Promise.all(quem.map((q) => c[q].entrar(`${SP}/codigo-${q}.txt`)));
for (const q of quem) { const r = await c[q].get("/api/plataforma/auth/eu/"); console.log("eu", q, r.status, r.json?.nome, r.txt.slice(0, 80)); }
salvar(c);
