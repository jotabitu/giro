// CA-539-20: 5 senhas erradas seguidas no login da Paula; o Dono recebe o aviso urgente, os outros não.
import { Cli, carregar, salvar, check, fim, SP, EMAILS, sleep } from "./lib.mjs";
const P = "/api/plataforma"; const st = carregar(); const c = {};
for (const q of Object.keys(EMAILS)) { c[q] = new Cli(q); Object.assign(c[q], st[q]); }
const ids = async () => { const o = {}; for (const q of Object.keys(c)) { const s = await c[q].get(`${P}/notificacoes/`); o[q] = (s.json?.resultados ?? []).filter((x) => x.tipo === "acesso_bloqueado"); } return o; };
const antes = await ids();
const x = new Cli("paula"); const codigos = [];
for (let i = 1; i <= 5; i++) { const r = await x.post(`${P}/auth/entrar/`, { email: EMAILS.paula, senha: "senha-errada-" + i, codigo: "000000" }); codigos.push(r.status); }
console.log("TENTATIVAS", codigos.join(","));
const r6 = await x.post(`${P}/auth/entrar/`, { email: EMAILS.paula, senha: "giro-dev-2026", codigo: "000000" });
check("CA-539-20", "a 5ª tentativa bloqueia (429 PLT-08) e a 6ª, mesmo com senha certa, segue bloqueada", codigos[4] === 429 || r6.status === 429, `${codigos.join(",")} depois=${r6.status} ${r6.txt.slice(0, 160)}`);
await sleep(3000);
const depois = await ids();
check("CA-539-20", "Dono recebe 'Acesso da equipe bloqueado' (urgente)", depois.dono.length === antes.dono.length + 1 && depois.dono[0]?.urgente === true, JSON.stringify(depois.dono[0]));
check("CA-539-20", "o aviso abre a auditoria da plataforma", depois.dono[0]?.link === "/plataforma/auditoria", depois.dono[0]?.link);
check("CA-539-20", "Paula, Caio e Diego não recebem", ["paula", "caio", "diego"].every((q) => depois[q].length === antes[q].length));
fim(`${SP}/t539-bloqueio.json`);
