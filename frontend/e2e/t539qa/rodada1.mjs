import { Cli, SP, EMAILS, check, fim, salvar, sleep } from "./lib.mjs";
import { writeFileSync } from "node:fs";
const P = "/api/plataforma";
const quem = Object.keys(EMAILS);
const c = Object.fromEntries(quem.map((q) => [q, new Cli(q)]));
await Promise.all(quem.map((q) => c[q].entrar(`${SP}/codigo-${q}.txt`)));
salvar(c);
const bruto = {};
const eu = {};
for (const q of quem) { const r = await c[q].get(`${P}/auth/eu/`); eu[q] = r.json; bruto[`eu_${q}`] = r.json; }
// CA-539-01/02/06 (API): cartão, rótulos, campos
const linha = { dono: "Dono", paula: "Financeiro", caio: "Sucesso do cliente", diego: "Suporte" };
for (const q of quem) {
  const e = eu[q];
  check("CA-539-01", `cartao.linha de ${q} é só a função`, e.cartao?.linha === linha[q] && !String(e.cartao?.linha).includes(" · "), JSON.stringify(e.cartao));
  check("CA-539-02", `eu de ${q} sem apelido/filiais`, !("apelido" in e) && !("filiais" in e) && !("como_chamar" in e) && !("rotulo_filiais" in e), Object.keys(e).join(","));
  check("CA-539-06", `2 etapas de ${q} ativa e obrigatória`, e.dois_fatores?.ativo === true && e.dois_fatores?.obrigatorio === true && e.dois_fatores?.obrigatorio_por === "plataforma", JSON.stringify(e.dois_fatores));
}
check("CA-539-03", "rotulos_da_funcao do Dono", eu.dono.rotulos_da_funcao?.feminino === "Dona" && eu.dono.rotulos_da_funcao?.masculino === "Dono", JSON.stringify(eu.dono.rotulos_da_funcao));
check("CA-539-03", "rotulos_da_funcao da Paula iguais", eu.paula.rotulos_da_funcao?.feminino === "Financeiro" && eu.paula.rotulos_da_funcao?.masculino === "Financeiro", JSON.stringify(eu.paula.rotulos_da_funcao));
// CA-539-06: sem desligar 2 etapas
const d2 = await c.dono.post(`${P}/auth/2fa/desativar/`, {});
check("CA-539-06", "não existe 2fa/desativar no painel", [404, 405].includes(d2.status), `${d2.status} ${d2.txt.slice(0, 120)}`);
// CA-539-03 forma de tratamento
let r = await c.paula.patch(`${P}/auth/eu/`, { forma_de_tratamento: "feminino" });
check("CA-539-03", "Paula feminino continua Financeiro", r.status === 200 && r.json.rotulo_funcao === "Financeiro" && r.json.cartao.linha === "Financeiro", `${r.status} ${r.json?.rotulo_funcao} ${r.json?.cartao?.linha}`);
r = await c.dono.patch(`${P}/auth/eu/`, { forma_de_tratamento: "feminino" });
check("CA-539-03", "Dono feminino vira Dona (rotulo e cartão)", r.status === 200 && r.json.rotulo_funcao === "Dona" && r.json.cartao.linha === "Dona", `${r.status} ${r.json?.rotulo_funcao} ${r.json?.cartao?.linha} funcao=${r.json?.funcao}`);
r = await c.dono.patch(`${P}/auth/eu/`, { forma_de_tratamento: "masculino" });
check("CA-539-03", "Dono masculino volta a Dono", r.json?.rotulo_funcao === "Dono", `${r.status} ${r.json?.rotulo_funcao}`);
r = await c.dono.patch(`${P}/auth/eu/`, { forma_de_tratamento: "" });
check("CA-539-03", "Dono sem escolha é Dono", r.json?.rotulo_funcao === "Dono");
await c.paula.patch(`${P}/auth/eu/`, { forma_de_tratamento: "" });
// campos que não mudam
r = await c.caio.patch(`${P}/auth/eu/`, { email: "x@giro.example", funcao: "dono", apelido: "Cai" });
check("CA-539-02", "PATCH recusa email/funcao/apelido", r.status === 400 && /não muda/i.test(r.txt), `${r.status} ${r.txt.slice(0, 250)}`);
// CA-539-04
r = await c.caio.patch(`${P}/auth/eu/`, { nome: "" });
check("CA-539-04", "nome vazio: Informe o nome.", r.status === 400 && r.txt.includes("Informe o nome."), r.txt.slice(0, 200));
r = await c.caio.patch(`${P}/auth/eu/`, { celular: "985551234" });
check("CA-539-04", "celular de 9 dígitos: Informe o celular com DDD.", r.status === 400 && r.txt.includes("Informe o celular com DDD."), r.txt.slice(0, 200));
r = await c.caio.patch(`${P}/auth/eu/`, { nome: "Caio Ribeiro Lima", celular: "(85) 98888-1234" });
check("CA-539-04", "Caio salva nome e celular juntos", r.status === 200 && r.json.nome === "Caio Ribeiro Lima" && String(r.json.celular).replace(/\D/g, "") === "85988881234" && r.json.cartao.nome === "Caio Ribeiro Lima", `${r.status} ${r.json?.nome} ${r.json?.celular} cartao=${r.json?.cartao?.nome}`);
r = await c.caio.patch(`${P}/auth/eu/`, { nome: "Caio Ribeiro Lima", celular: "(85) 98888-1234" });
const ev1 = await c.dono.get(`${P}/auditoria/eventos/`);
const evs = ev1.json?.resultados ?? ev1.json?.results ?? [];
bruto.auditoria_pos_caio = evs.slice(0, 5);
const editou = evs.filter((e) => JSON.stringify(e).includes("editar_meus_dados"));
check("CA-539-04", "auditoria da plataforma tem usuario.editar_meus_dados", editou.length >= 1, `n=${editou.length} total=${evs.length}`);
const unico = JSON.stringify(editou[0] ?? {});
check("CA-539-04", "evento sem os valores (nome/celular)", editou.length >= 1 && !unico.includes("Caio Ribeiro Lima") && !unico.includes("98888"), unico.slice(0, 300));
check("CA-539-04", "salvar de novo sem mudar não grava 2º evento", editou.length === 1, `eventos=${editou.length}`);
// CA-539-05 e-mail
for (const alvo of ["paula@giro.example", "larissa@giro.example"]) {
  r = await c.diego.post(`${P}/auth/eu/email/`, { email_novo: alvo, senha: "giro-dev-2026" });
  check("CA-539-05", `troca para ${alvo} recusada`, r.status === 409 && r.txt.includes("Este e-mail já é usado por outra pessoa da equipe Giro."), `${r.status} ${r.txt.slice(0, 200)}`);
}
r = await c.diego.post(`${P}/auth/eu/email/`, { email_novo: "diego.santos@giro.example", senha: "giro-dev-2026" });
check("CA-539-05", "troca para diego.santos@ aceita (link ao e-mail novo)", r.status >= 200 && r.status < 300, `${r.status} ${r.txt.slice(0, 200)}`);
bruto.email_diego = r.json;
let ultimo = r;
for (let i = 0; i < 3; i++) ultimo = await c.diego.post(`${P}/auth/eu/email/`, { email_novo: `diego.${i}@giro.example`, senha: "giro-dev-2026" });
check("CA-539-05", "4º pedido na hora é recusado (limite de 3 por hora)", ultimo.status === 429, `${ultimo.status} ${ultimo.txt.slice(0, 200)}`);
await c.diego.del(`${P}/auth/eu/email/`);
// CA-539-07 sessões
for (const q of quem) {
  r = await c[q].get(`${P}/auth/sessoes/`);
  bruto[`sessoes_${q}`] = r.json;
  const l = r.json?.resultados ?? r.json?.sessoes ?? [];
  check("CA-539-07", `sessões de ${q}: lista não vazia, a atual primeiro`, r.status === 200 && l.length >= 1 && /atual|este/i.test(JSON.stringify(l[0])), `${r.status} ${JSON.stringify(r.json).slice(0, 350)}`);
}
let temChamado = false;
// CA-539-09 avisos
const esp = {
  dono: ["empresa_nova", "teste_acabando", "fatura_atrasada", "cartao_recusado", "empresa_suspensa", "cancelamento_marcado", "suporte_bloqueado"],
  paula: ["fatura_atrasada", "cartao_recusado", "empresa_suspensa"],
  caio: ["empresa_nova", "teste_acabando", "empresa_suspensa", "cancelamento_marcado", "suporte_bloqueado"],
  diego: ["empresa_suspensa", "suporte_bloqueado"],
};
for (const q of quem) {
  r = await c[q].get(`${P}/auth/eu/avisos/`);
  const g = (r.json?.resultados ?? []).map((x) => x.grupo);
  const todosLigados = (r.json?.resultados ?? []).every((x) => x.ligado === true);
  check("CA-539-09", `avisos de ${q}: grupos e ordem certos, todos ligados`, JSON.stringify(g) === JSON.stringify(esp[q]) && todosLigados, `${g.join(",")} ligados=${todosLigados}`);
  if (/chamado/i.test(r.txt)) { temChamado = true; check("CA-539-23", `chave de chamado em ${q}`, false, r.txt.slice(0, 200)); }
}
check("CA-539-23", "nenhuma chave de chamado nos avisos de nenhuma função", !temChamado);
for (const g of ["resumo_do_dia", "compra_espera", "acesso_bloqueado", "ligar_para_empresa", "fatura_atrasada"]) {
  r = await c.diego.patch(`${P}/auth/eu/avisos/`, { grupo: g, ligado: false });
  check("CA-539-09", `Diego não liga/desliga ${g}`, r.status === 400 && r.txt.includes("Este aviso não está disponível para a sua função."), `${r.status} ${r.txt.slice(0, 160)}`);
}
// sino antes
const sino = {};
for (const q of quem) { r = await c[q].get(`${P}/notificacoes/`); sino[q] = r.json; bruto[`sino_antes_${q}`] = r.json; }
check("CA-539-11", "sino responde com nao_lidas e resultados", quem.every((q) => typeof sino[q]?.nao_lidas === "number" && Array.isArray(sino[q]?.resultados)), JSON.stringify(sino.dono).slice(0, 300));
// CA-539-10 cobrar FAT-0003 com a Paula
const fat = await c.paula.get(`${P}/faturas/`);
bruto.faturas = fat.json;
const lista = fat.json?.resultados ?? fat.json?.results ?? [];
const f3 = lista.find((x) => x.codigo === "FAT-0003");
check("CA-539-10", "FAT-0003 da Roda Vida achada na lista", !!f3, `${fat.status} n=${lista.length}`);
const atividadeAntes = await c.paula.get(`${P}/auth/eu/atividade/`);
check("CA-539-10", "Paula sem eventos: lista vazia", atividadeAntes.status === 200 && (atividadeAntes.json?.resultados ?? []).length === 0, JSON.stringify(atividadeAntes.json).slice(0, 200));
if (f3) {
  r = await c.paula.post(`${P}/faturas/${f3.id}/cobrar/`, {});
  check("CA-539-10", "Paula cobra a FAT-0003", r.status === 200 || r.status === 201, `${r.status} ${r.txt.slice(0, 200)}`);
  const at = await c.paula.get(`${P}/auth/eu/atividade/`);
  const l = at.json?.resultados ?? [];
  check("CA-539-10", "atividade da Paula mostra o evento, sem R$", l.length >= 1 && !/R\$/.test(JSON.stringify(l[0])) && /FAT-0003/.test(JSON.stringify(l[0])), JSON.stringify(at.json).slice(0, 300));
  check("CA-539-10", "ver_tudo false para a Paula", at.json?.ver_tudo === false, `ver_tudo=${at.json?.ver_tudo}`);
}
const atD = await c.dono.get(`${P}/auth/eu/atividade/`);
check("CA-539-10", "ver_tudo true para o Dono", atD.json?.ver_tudo === true, JSON.stringify(atD.json).slice(0, 300));
// CA-539-13 criar Motos Litoral
const planos = await c.dono.get(`${P}/planos/`);
const lp = planos.json?.resultados ?? planos.json ?? [];
const prof = Array.isArray(lp) ? lp.find((p) => /profissional/i.test(p.nome)) : null;
bruto.planos = planos.json;
r = await c.dono.post(`${P}/empresas/`, { razao_social: "Motos Litoral Ltda", nome_exibicao: "Motos Litoral", cnpj: "11222333000181", subdominio: "motoslitoral", cidade: "Natal", uf: "RN", plano_id: prof?.id, ciclo: "mensal", administrador: { nome: "Fernanda Lima", email: "fernanda@motoslitoral.com.br", celular: "84999990000", aceita_whatsapp: true } });
check("CA-539-13", "Dono cria a Motos Litoral (202)", r.status === 202, `${r.status} ${r.txt.slice(0, 300)}`);
const chave = r.json?.pedido?.chave;
let empId = null;
for (let i = 0; i < 40 && chave; i++) { await sleep(2000); const p = await c.dono.get(`${P}/empresas/pedidos/${chave}/`); if (p.json?.status === "pronto") { empId = p.json?.empresa?.id; break; } if (p.json?.status === "falhou") { check("CA-539-13", "pedido falhou", false, p.txt.slice(0, 300)); break; } }
check("CA-539-13", "empresa criada", !!empId, `id=${empId}`);
await sleep(3000);
// CA-539-18b: Paula suspende a Pedalada (no lugar da Roda Vida, que fica para o D+7 e o D+15)
const emps = await c.dono.get(`${P}/empresas/`);
const lemp = emps.json?.resultados ?? emps.json?.results ?? [];
bruto.empresas = lemp.map((e) => ({ id: e.id, nome: e.nome_exibicao ?? e.nome }));
const ped = lemp.find((e) => /pedalada/i.test(e.nome_exibicao ?? e.nome));
if (ped) {
  r = await c.paula.post(`${P}/empresas/${ped.id}/suspender/`, { motivo: "uso_indevido", detalhe: "QA T-539 conferência do aviso", nome_confirmacao: "Pedalada Motos" });
  check("CA-539-18", "Paula suspende a Pedalada", r.status === 200, `${r.status} ${r.txt.slice(0, 300)}`);
}
await sleep(4000);
// sinos depois
const depois = {};
for (const q of quem) { r = await c[q].get(`${P}/notificacoes/`); depois[q] = r.json; bruto[`sino_depois_${q}`] = r.json; }
const tipos = (q) => (depois[q]?.resultados ?? []).map((x) => `${x.tipo}|${x.titulo}|${x.link}|u=${x.urgente}`);
console.log("TIPOS", JSON.stringify(Object.fromEntries(quem.map((q) => [q, tipos(q)])), null, 1));
const tem = (q, t) => (depois[q]?.resultados ?? []).some((x) => x.tipo === t);
check("CA-539-13", "Caio recebe Empresa nova", tem("caio", "empresa_nova"));
check("CA-539-13", "Dono NÃO recebe Empresa nova (foi ele que criou)", !tem("dono", "empresa_nova"));
check("CA-539-13", "Paula e Diego não recebem Empresa nova", !tem("paula", "empresa_nova") && !tem("diego", "empresa_nova"));
const en = (depois.caio?.resultados ?? []).find((x) => x.tipo === "empresa_nova");
check("CA-539-13", "link da Empresa nova abre o detalhe da empresa", !!en && en.link === `/plataforma/empresas/${empId}`, en ? `${en.titulo} ${en.link}` : "sem aviso");
for (const q of ["dono", "caio", "diego"]) check("CA-539-18", `${q} recebe Empresa suspensa (Paula suspendeu)`, tem(q, "empresa_suspensa"));
check("CA-539-18", "Paula NÃO recebe a suspensão que ela fez", !tem("paula", "empresa_suspensa"));
// CA-539-12 isolamento
const aviso = (depois.caio?.resultados ?? [])[0];
if (aviso) { r = await c.diego.post(`${P}/notificacoes/${aviso.id}/ler/`, {}); check("CA-539-12", "Diego não abre aviso do Caio (404)", r.status === 404, `${r.status}`); }
// CA-539-11 ler / ler-todas
const antes = depois.caio.nao_lidas;
if (aviso) { await c.caio.post(`${P}/notificacoes/${aviso.id}/ler/`, {}); const n = await c.caio.get(`${P}/notificacoes/`); check("CA-539-11", "ler um aviso baixa o contador em 1", n.json.nao_lidas === antes - 1, `${antes} -> ${n.json.nao_lidas}`); }
const nl = await c.caio.get(`${P}/notificacoes/?nao_lidas=true`);
check("CA-539-11", "filtro nao_lidas só traz não lidos", (nl.json?.resultados ?? []).every((x) => !x.lida_em), JSON.stringify(nl.json).slice(0, 200));
r = await c.caio.post(`${P}/notificacoes/ler-todas/`, {});
const nz = await c.caio.get(`${P}/notificacoes/`);
check("CA-539-11", "marcar todas zera o contador", nz.json.nao_lidas === 0, `${r.status} nao_lidas=${nz.json.nao_lidas}`);
fim(`${SP}/t539-rodada1.json`);
writeFileSync(`${SP}/t539-rodada1-bruto.json`, JSON.stringify(bruto, null, 1));
salvar(c);
