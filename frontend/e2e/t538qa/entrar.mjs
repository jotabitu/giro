// Login das pessoas passadas como "nome" ou "nome:rotulo:User-Agent". Grava as sessões no estado.
import { Cli, carregar, salvar, SP } from "./lib.mjs";
const c = carregar();
const pedidos = process.argv.slice(2).map((a) => { const [q, r, ua] = a.split("|"); return { q, r: r || q, ua: ua || null }; });
for (const p of pedidos) { const cli = new Cli(p.q, p.r); await cli.entrar(`${SP}/codigo-${p.r}.txt`, p.ua); c[p.r] = cli; const e = await cli.get(cli.prefixo + (cli.prefixo === "/api" ? "/auth/eu/" : "/auth/eu/")); console.log("eu", p.r, e.status, e.json?.nome, e.json?.cartao?.linha); salvar(c); }
