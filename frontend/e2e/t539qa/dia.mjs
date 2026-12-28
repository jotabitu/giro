// Lê os sinos das 4 pessoas com as sessões salvas e lista os avisos (id, tipo, título, link, urgente, lida).
import { Cli, carregar, salvar, EMAILS, SP } from "./lib.mjs";
import { writeFileSync } from "node:fs";
const rotulo = process.argv[2] ?? "dia"; const st = carregar(); const c = {}; const saida = {};
for (const q of Object.keys(EMAILS)) {
  c[q] = new Cli(q); Object.assign(c[q], st[q]);
  let r = await c[q].get("/api/plataforma/notificacoes/");
  if (r.status === 401) { const n = await c[q].renovar(); console.log("renovar", q, n.status); r = await c[q].get("/api/plataforma/notificacoes/"); }
  saida[q] = r.json;
  console.log(`== ${q} status=${r.status} nao_lidas=${r.json?.nao_lidas}`);
  for (const x of r.json?.resultados ?? []) console.log(`   #${x.id} ${x.criado_em} ${x.tipo} | ${x.titulo} | ${x.link} | urgente=${x.urgente} | ${x.lida_em ? "lida" : "nova"}`);
}
salvar(c); writeFileSync(`${SP}/t539-${rotulo}.json`, JSON.stringify(saida, null, 1));
