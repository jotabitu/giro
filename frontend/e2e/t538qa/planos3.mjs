import { carregar, check, fim, SP } from "./lib.mjs";
const c = carregar();
const D = c.dono;
const P = "/api/plataforma/planos/";
const lista = async () => (await D.get(P)).json.resultados;
const plano = async (nome) => (await lista()).find((p) => p.nome === nome);
const det = async (id) => (await D.get(`${P}${id}/`)).json;
const campos = (p) => ({ nome: p.nome, preco_mensal_centavos: p.preco_mensal_centavos, meses_cobrados_no_anual: p.meses_cobrados_no_anual, limite_veiculos: p.limite_veiculos, limite_filiais: p.limite_filiais, limite_usuarios: p.limite_usuarios, recursos: p.recursos, descricao: p.descricao, inclui: p.inclui, a_mais: p.a_mais, a_venda: p.a_venda, destaque: p.destaque });
const edit = async (p, mud) => { const d = await det(p.id); return D.patch(`${P}${p.id}/`, { ...campos(d), ...mud, atualizado_em: d.atualizado_em }); };
let r;
// restaura o Profissional (à venda, com selo)
r = await edit(await plano("Profissional"), { a_venda: true }); console.log("restaura venda", r.status);
r = await edit(await plano("Profissional"), { destaque: true }); console.log("restaura selo", r.status);
const CO = await plano("Completo"); const textos = { descricao: CO.descricao, inclui: CO.inclui };
// 1) à venda sem texto
r = await edit(CO, { descricao: "", inclui: [] }); console.log("limpa textos (fora da venda)", r.status);
r = await edit(await plano("Completo"), { a_venda: true });
check("33", "Completo à venda sem frase curta e sem 'O que inclui': recusado com a frase", (r.status === 400 || r.status === 409) && /Para pôr à venda, escreva a frase curta e o que o plano inclui\./.test(r.txt), `${r.status} ${r.txt.slice(0, 200)}`);
// 2) selo fora da venda
r = await edit(await plano("Completo"), { destaque: true });
check("33", "selo em plano fora da venda: 'O selo só vai num plano à venda.'", r.status === 400 && /O selo só vai num plano à venda\./.test(r.txt), `${r.status} ${r.txt.slice(0, 200)}`);
await edit(await plano("Completo"), textos);
// 3) último plano à venda
r = await edit(await plano("Essencial"), { a_venda: false });
check("33", "Essencial fora da venda: 200 (Pedalada e Vento Sul seguem nele)", r.status === 200, `${r.status}`);
const comp = await D.get("/api/plataforma/empresas/");
console.log("INFO planos das empresas", JSON.stringify(comp.json.resultados.map((e) => [e.nome_exibicao, e.plano?.nome])));
r = await edit(await plano("Profissional"), { a_venda: false });
check("33", "tirar também o Profissional: 'Deixe pelo menos um plano na página de compra.'", r.status === 409 && /Deixe pelo menos um plano na página de compra\./.test(r.txt), `${r.status} ${r.txt.slice(0, 200)}`);
const opc = await D.get("/api/plataforma/empresas/3/mudar-plano/"); console.log("INFO mudar plano da Pedalada", opc.status, JSON.stringify(opc.json?.planos?.map((p) => [p.nome, p.atual, p.a_venda])).slice(0, 300) || opc.txt.slice(0, 300));
r = await edit(await plano("Essencial"), { a_venda: true });
check("33", "Essencial volta à venda", r.status === 200);
// Completo à venda: selo vai do Profissional
r = await edit(await plano("Completo"), { a_venda: true });
check("33", "Completo à venda com os textos dele: 200", r.status === 200 && r.json?.plano?.a_venda === true, `${r.status} ${r.txt.slice(0, 120)}`);
r = await edit(await plano("Completo"), { destaque: true });
const ls = await lista();
check("33", "selo no Completo tira o do Profissional", r.status === 200 && ls.find((p) => p.nome === "Profissional").destaque === false && ls.find((p) => p.nome === "Completo").destaque === true, JSON.stringify(ls.map((p) => [p.nome, p.a_venda, p.destaque])));
// volta ao seed
await edit(await plano("Completo"), { destaque: false });
await edit(await plano("Completo"), { a_venda: false });
await edit(await plano("Profissional"), { destaque: true });
const fin = await lista();
check("33", "estado final igual ao seed (selo no Profissional, Completo fora da venda)", fin.find((p) => p.nome === "Profissional").destaque && fin.find((p) => p.nome === "Profissional").a_venda && !fin.find((p) => p.nome === "Completo").a_venda, JSON.stringify(fin.map((p) => [p.nome, p.a_venda, p.destaque])));
// 4) plano mudou no meio
const PR = await plano("Profissional"); const d0 = await det(PR.id);
r = await D.patch(`${P}${PR.id}/`, { ...campos(d0), descricao: d0.descricao + " ", atualizado_em: d0.atualizado_em }); console.log("1ª pessoa salva", r.status);
const d1 = await det(PR.id); console.log("descricao igual?", d1.descricao === d0.descricao, "atualizado_em mudou?", d1.atualizado_em !== d0.atualizado_em);
r = await D.patch(`${P}${PR.id}/`, { ...campos(d0), descricao: "Outra frase curta", atualizado_em: d0.atualizado_em });
check("35", "salvar com a tela velha: 409 'Este plano mudou depois que você abriu...'", r.status === 409 && /Este plano mudou depois que você abriu\. Abra de novo para ver como ficou\./.test(r.txt), `${r.status} ${r.txt.slice(0, 200)}`);
r = await D.patch(`${P}${PR.id}/`, { ...campos(d0), descricao: d0.descricao, preco_mensal_centavos: 16001, atualizado_em: d0.atualizado_em });
console.log("preço mudou com tela velha:", r.status, r.txt.slice(0, 120));
const d2 = await det(PR.id);
r = await D.patch(`${P}${PR.id}/`, { ...campos(d2), preco_mensal_centavos: 16000, descricao: d0.descricao, atualizado_em: d2.atualizado_em });
fim(`${SP}/planos3.json`);
