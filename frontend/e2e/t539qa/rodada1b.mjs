import { Cli, carregar, check, fim, SP, EMAILS, sleep } from "./lib.mjs";
const P = "/api/plataforma"; const st = carregar();
const c = {}; for (const q of Object.keys(EMAILS)) { c[q] = new Cli(q); Object.assign(c[q], st[q]); }
const eu = await c.caio.get(`${P}/auth/eu/`);
if (eu.status !== 200) { const r = await c.caio.renovar(); console.log("renovar caio", r.status); }
await sleep(62000);
const s = await c.caio.get(`${P}/notificacoes/`);
console.log("CAIO", s.status, JSON.stringify((s.json?.resultados ?? []).map((x) => `${x.tipo}|${x.titulo}|${x.link}|${x.lida_em ? "lida" : "nova"}`)));
const tem = (t) => (s.json?.resultados ?? []).some((x) => x.tipo === t);
check("CA-539-13", "Caio recebe Empresa nova da Motos Litoral", (s.json?.resultados ?? []).some((x) => x.tipo === "empresa_nova" && /Motos Litoral/.test(x.titulo)), "");
const en = (s.json?.resultados ?? []).find((x) => x.tipo === "empresa_nova" && /Motos Litoral/.test(x.titulo));
check("CA-539-13", "link abre o detalhe da empresa nova", !!en && /^\/plataforma\/empresas\/\d+$/.test(en.link), en ? `${en.titulo} ${en.link}` : "sem aviso");
check("CA-539-18", "Caio recebe Empresa suspensa (Pedalada)", (s.json?.resultados ?? []).some((x) => x.tipo === "empresa_suspensa"), "");
const d = await c.dono.get(`${P}/notificacoes/`);
console.log("DONO", d.status, JSON.stringify((d.json?.resultados ?? []).map((x) => `${x.tipo}|${x.titulo}|${x.link}`)));
check("CA-539-13", "Dono NÃO recebe Empresa nova da Motos Litoral (ele criou)", !(d.json?.resultados ?? []).some((x) => /Motos Litoral/.test(x.titulo)), "");
const a = (s.json?.resultados ?? [])[0];
const antes = s.json?.nao_lidas;
if (a) { await c.caio.post(`${P}/notificacoes/${a.id}/ler/`, {}); const n = await c.caio.get(`${P}/notificacoes/`); check("CA-539-11", "ler um aviso baixa o contador em 1", n.json?.nao_lidas === antes - 1, `${antes} -> ${n.json?.nao_lidas}`); }
const nl = await c.caio.get(`${P}/notificacoes/?nao_lidas=true`);
check("CA-539-11", "filtro nao_lidas só traz não lidos", nl.status === 200 && (nl.json?.resultados ?? []).every((x) => !x.lida_em), `${nl.status}`);
const lt = await c.caio.post(`${P}/notificacoes/ler-todas/`, {});
const nz = await c.caio.get(`${P}/notificacoes/`);
check("CA-539-11", "marcar todas zera o contador", nz.json?.nao_lidas === 0, `${lt.status} ${nz.json?.nao_lidas}`);
const o = await c.diego.post(`${P}/notificacoes/${a?.id}/ler/`, {});
check("CA-539-12", "Diego não abre o aviso do Caio (404)", o.status === 404, `${o.status}`);
fim(`${SP}/t539-rodada1b.json`);
