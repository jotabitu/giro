import { Cli, carregar, salvar } from "./lib.mjs";
const c = carregar();
for (const q of process.argv.slice(2)) { c[q] = new Cli(q); await c[q].entrar(null); console.log(q, (await c[q].get("/api/auth/eu/")).status); }
salvar(c);
