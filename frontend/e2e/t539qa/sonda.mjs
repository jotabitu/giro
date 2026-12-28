import { Cli, carregar } from "./lib.mjs";
const st = carregar(); const c = new Cli("dono"); Object.assign(c, st.dono);
const t0 = Date.now(); const out = [];
for (let i = 1; i <= 40; i++) { const r = await c.get("/api/plataforma/notificacoes/"); out.push(r.status); if (r.status === 429) { console.log("429 na requisição", i, "após", Date.now() - t0, "ms", r.txt.slice(0, 160)); break; } }
console.log(out.join(","));
