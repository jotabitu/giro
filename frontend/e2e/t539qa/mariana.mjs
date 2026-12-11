// Mariana (administradora da Moto Rápida): bloqueia o suporte, marca e desfaz o cancelamento, escolhe a forma de pagamento.
// Observa os sinos da equipe Giro (sessões salvas) antes e depois de cada ação. CA-539-19, 21, 12.
import { Cli, carregar, salvar, check, fim, SP, EMAILS, sleep } from "./lib.mjs";
import { readFileSync, writeFileSync, existsSync } from "node:fs";
const P = "/api/plataforma";
const st = carregar(); const eq = {};
for (const q of Object.keys(EMAILS)) { eq[q] = new Cli(q); Object.assign(eq[q], st[q]); }
const m = new Cli("mariana"); m.host = "motorapida.localhost:3000";
const arq = `${SP}/codigo-mariana.txt`;
console.log(`PEDIR_CODIGO mariana ${new Date().toISOString()} ${arq}`);
let cod = "";
for (let i = 0; i < 900; i++) { if (existsSync(arq)) { const s = readFileSync(arq, "utf8").trim(); if (/^\d{6}$/.test(s)) { cod = s; writeFileSync(arq, ""); break; } } await sleep(1000); }
if (!cod) throw new Error("sem código da Mariana");
let r = await m.post("/api/auth/entrar/", { email: "mariana@motorapida.com.br", senha: "giro-dev-2026", aparelho: "desktop" });
if (r.json?.etapa !== "verificar_2fa") throw new Error("login Mariana: " + r.txt.slice(0, 200));
m.access = r.json.token_pre_2fa;
r = await m.post("/api/auth/2fa/verificar/", { codigo: cod });
if (r.json?.etapa !== "pronto") throw new Error("2fa Mariana: " + r.txt.slice(0, 200));
m.access = r.json.access;
const ids = async () => { const o = {}; for (const q of Object.keys(eq)) { const s = await eq[q].get(`${P}/notificacoes/`); o[q] = new Map((s.json?.resultados ?? []).map((x) => [x.id, x])); if (s.status !== 200) console.log("sino", q, s.status); } return o; };
const delta = (a, b, tipo) => Object.fromEntries(Object.keys(b).map((q) => [q, [...b[q].values()].filter((x) => !a[q].has(x.id) && x.tipo === tipo)]));
const resumo = (d) => JSON.stringify(Object.fromEntries(Object.entries(d).map(([q, l]) => [q, l.map((x) => `${x.titulo} -> ${x.link}`)])));
// CA-539-21 suporte bloqueado
let antes = await ids();
r = await m.post("/api/suporte/bloquear/", {});
check("CA-539-21", "Mariana bloqueia o suporte (200)", r.status === 200 && r.json?.bloqueado === true, `${r.status} ${r.txt.slice(0, 160)}`);
await sleep(3000);
let depois = await ids(); let d = delta(antes, depois, "suporte_bloqueado");
console.log("DELTA suporte_bloqueado", resumo(d));
check("CA-539-21", "Diego, Caio e Dono recebem 'Suporte bloqueado'", ["diego", "caio", "dono"].every((q) => d[q].length === 1), resumo(d));
check("CA-539-21", "Paula não recebe", d.paula.length === 0);
const sb = d.caio[0];
check("CA-539-21", "o aviso abre o detalhe da Moto Rápida", !!sb && /^\/plataforma\/empresas\/\d+$/.test(sb.link) && /Moto Rápida/.test(sb.titulo), sb ? `${sb.titulo} ${sb.link}` : "sem aviso");
await m.post("/api/suporte/liberar/", {});
// CA-539-19 cancelamento marcado e desfeito
antes = await ids();
r = await m.post("/api/assinatura/cancelamento/", { motivo: "preco_alto", nome_confirmacao: "Moto Rápida" });
check("CA-539-19", "Mariana marca o cancelamento", r.status === 200, `${r.status} ${r.txt.slice(0, 200)}`);
await sleep(3000);
depois = await ids(); d = delta(antes, depois, "cancelamento_marcado");
console.log("DELTA cancelamento", resumo(d));
check("CA-539-19", "Dono e Caio recebem 'Cancelamento marcado'", d.dono.length === 1 && d.caio.length === 1, resumo(d));
check("CA-539-19", "Paula e Diego não recebem", d.paula.length === 0 && d.diego.length === 0);
antes = depois;
r = await m.del("/api/assinatura/cancelamento/");
check("CA-539-19", "Mariana desfaz o cancelamento", r.status === 200, `${r.status} ${r.txt.slice(0, 200)}`);
await sleep(3000);
depois = await ids(); d = delta(antes, depois, "cancelamento_marcado");
console.log("DELTA desfazer", resumo(d));
check("CA-539-19", "ao desfazer, Dono e Caio recebem de novo", d.dono.length === 1 && d.caio.length === 1, resumo(d));
// CA-539-12 separação plataforma x locadora
const sm = await m.get("/api/notificacoes/");
const tiposPainel = ["empresa_nova", "compra_espera", "teste_acabando", "fatura_atrasada", "cartao_recusado", "ligar_para_empresa", "empresa_suspensa", "cancelamento_marcado", "acesso_bloqueado", "suporte_bloqueado"];
check("CA-539-12", "sino da Mariana não tem nenhum aviso do painel", sm.status === 200 && !(sm.json?.resultados ?? []).some((x) => tiposPainel.includes(x.tipo)), `${sm.status} tipos=${[...new Set((sm.json?.resultados ?? []).map((x) => x.tipo))].join(",")}`);
let temLocadora = false; for (const q of Object.keys(eq)) { const s = await eq[q].get(`${P}/notificacoes/`); if ((s.json?.resultados ?? []).some((x) => /parcela|limite do plano|locação|vistoria/i.test(`${x.tipo} ${x.titulo}`))) temLocadora = true; }
check("CA-539-12", "nenhum aviso de locadora no sino do painel", !temLocadora);
// forma de pagamento (para o CA-539-16 e CA-539-15 com forma)
r = await m.req("PUT", "/api/assinatura/forma-pagamento/", { forma: "boleto" });
console.log("FORMA", r.status, r.txt.slice(0, 200));
fim(`${SP}/t539-mariana.json`);
