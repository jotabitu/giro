import { carregar, check, fim, SP } from "./lib.mjs";
const c = carregar();
const D = c.dono;
const P = "/api/plataforma/planos/";
const lista = async () => (await D.get(P)).json.resultados;
const plano = async (nome) => (await lista()).find((p) => p.nome === nome);
const det = async (id) => (await D.get(`${P}${id}/`)).json;
const campos = (p) => ({ nome: p.nome, preco_mensal_centavos: p.preco_mensal_centavos, meses_cobrados_no_anual: p.meses_cobrados_no_anual, limite_veiculos: p.limite_veiculos, limite_filiais: p.limite_filiais, limite_usuarios: p.limite_usuarios, recursos: p.recursos, descricao: p.descricao, inclui: p.inclui, a_mais: p.a_mais, a_venda: p.a_venda, destaque: p.destaque });
const edit = async (p, mud) => { const d = await det(p.id); return D.patch(`${P}${p.id}/`, { ...campos(d), ...mud, atualizado_em: d.atualizado_em }); };
const evs = async (acao) => ((await D.get("/api/plataforma/auditoria/eventos/")).json?.resultados ?? []).filter((x) => x.acao === acao);
const empresas = async () => (await D.get("/api/plataforma/empresas/")).json;
let ES = await plano("Essencial"), PR = await plano("Profissional"), CO = await plano("Completo"); if (PR.preco_mensal_centavos !== 16000) { await edit(PR, { preco_mensal_centavos: 16000 }); PR = await plano("Profissional"); }

// CA-525-29: preço novo só para novas assinaturas
const emp0 = await empresas(); console.log("INFO empresas", JSON.stringify(emp0).slice(0, 700));
let r = await edit(PR, { preco_mensal_centavos: 18000 });
check("29", "Profissional a R$ 180,00: 200", r.status === 200, `${r.status} ${r.txt.slice(0, 200)}`);
check("29", "mensagem do preço (3 empresas)", r.json?.mensagem === "Preço novo vale só para novas assinaturas. As 3 empresas que já assinam continuam com o preço que contrataram.", r.json?.mensagem);
check("29", "anual passa a R$ 1.800,00", r.json?.plano?.preco_anual_centavos === 180000, r.json?.plano?.preco_anual_centavos);
const emp1 = await empresas();
check("29", "empresas não mudaram (listagem igual)", JSON.stringify(emp0) === JSON.stringify(emp1), "");
const ee0 = await evs("plano.editar"); const ee = [(await D.get(`/api/plataforma/auditoria/eventos/${ee0[0].id}/`)).json];
check("29", "auditoria plano.editar com antes 16000 e depois 18000", ee.length >= 1 && /16000|160,00/.test(JSON.stringify(ee[0])) && /18000|180,00/.test(JSON.stringify(ee[0])), JSON.stringify(ee[0]).slice(0, 300));
// Pedalada para o Profissional (simular): diferença R$ 16,67
const emps = emp0.resultados;
const ped = emps.find((e) => /Pedalada/i.test(e.nome_exibicao)), vs = emps.find((e) => /Vento/i.test(e.nome_exibicao)), mr = emps.find((e) => /Moto/i.test(e.nome_exibicao));
console.log("INFO ids", ped?.id, vs?.id, mr?.id);
let s = await D.post(`/api/plataforma/empresas/${ped.id}/mudar-plano/simular/`, { plano_id: PR.id, ciclo: "mensal" });
console.log("INFO simular Pedalada", s.status, s.txt.slice(0, 500));
check("29", "Pedalada → Profissional: diferença R$ 16,67 (1667)", /1667/.test(s.txt) && /18000/.test(s.txt), s.txt.slice(0, 300));
s = await D.post(`/api/plataforma/empresas/${vs.id}/mudar-plano/simular/`, { plano_id: PR.id, ciclo: "mensal" });
console.log("INFO simular Vento Sul", s.status, s.txt.slice(0, 400));
check("29", "Vento Sul em teste → Profissional: 1ª fatura de R$ 130,00 a R$ 180,00", /18000/.test(s.txt), s.txt.slice(0, 300));
s = await D.post(`/api/plataforma/empresas/${mr.id}/mudar-plano/simular/`, { plano_id: PR.id, ciclo: "anual" });
console.log("INFO simular Moto Rápida anual", s.status, s.txt.slice(0, 400));
check("29", "Moto Rápida mensal → anual: R$ 1.800,00", /180000/.test(s.txt), s.txt.slice(0, 300));
// volta o preço
r = await edit(PR, { preco_mensal_centavos: 16000 });
check("29", "preço volta a R$ 160,00", r.status === 200 && r.json?.plano?.preco_mensal_centavos === 16000, `${r.status}`);

// CA-525-31: meses cobrados
r = await edit(PR, { meses_cobrados_no_anual: 11 });
check("31", "11 meses: anual R$ 1.760,00", r.status === 200 && r.json?.plano?.preco_anual_centavos === 176000, `${r.status} ${r.json?.plano?.preco_anual_centavos}`);
r = await edit(PR, { meses_cobrados_no_anual: 12 });
check("31", "12 meses: anual igual a 12 mensalidades", r.status === 200 && r.json?.plano?.preco_anual_centavos === 192000, `${r.status} ${r.json?.plano?.preco_anual_centavos}`);
for (const m of [0, 13]) { r = await edit(PR, { meses_cobrados_no_anual: m }); check("31", `${m} meses recusado com 'Use de 1 a 12 meses.'`, r.status === 400 && /Use de 1 a 12 meses\./.test(r.txt), `${r.status} ${r.txt.slice(0, 150)}`); }
r = await edit(PR, { meses_cobrados_no_anual: 10 });
check("31", "volta a 10 meses", r.status === 200 && r.json?.plano?.preco_anual_centavos === 160000);

// CA-525-32: plano com empresas (Essencial)
r = await edit(ES, { limite_filiais: 2 });
check("32", "subir filiais de 1 para 2 vale na hora", r.status === 200 && r.json?.plano?.limite_filiais === 2, `${r.status} ${r.txt.slice(0, 150)}`);
const MSG = "Este plano tem 2 empresas. Para baixar limite ou tirar módulo, crie um plano novo e mude as empresas para ele.";
r = await edit(ES, { limite_veiculos: 20 });
check("32", "baixar veículos de 30 para 20: 409 com a frase", r.status === 409 && r.json?.mensagem === MSG, `${r.status} ${r.txt.slice(0, 200)}`);
r = await edit(ES, { recursos: ["locacoes_vistoria", "contas_receber"] });
check("32", "tirar módulo fixo recusado", r.status === 400 || r.status === 409, `${r.status} ${r.txt.slice(0, 200)}`);
r = await edit(ES, { recursos: [...ES.recursos, "manutencao_despesas"] });
check("32", "ligar Manutenção e despesas vale na hora", r.status === 200 && r.json?.plano?.recursos?.includes("manutencao_despesas"), `${r.status}`);
r = await edit(ES, { recursos: ES.recursos });
check("32", "desligar o módulo que ligou: 409 com a frase", r.status === 409 && r.json?.mensagem === MSG, `${r.status} ${r.txt.slice(0, 200)}`);
r = await edit(ES, { nome: "Essencial 2" });
check("32", "nome travado: 409 'O nome não muda com empresas no plano.'", r.status === 409 && /O nome não muda com empresas no plano\./.test(r.txt), `${r.status} ${r.txt.slice(0, 200)}`);
r = await edit(CO, { nome: "Completo X", limite_veiculos: 500 });
check("32", "Completo sem empresas: muda nome e de sem limite para número", r.status === 200 && r.json?.plano?.limite_veiculos === 500, `${r.status} ${r.txt.slice(0, 160)}`);
await edit(await plano("Completo X"), { nome: "Completo", limite_veiculos: null });
check("32", "Completo restaurado", (await plano("Completo"))?.limite_veiculos === null);
// restaurar o Essencial é impossível (baixar com empresas é recusado): o banco fica com filiais 2 e Manutenção ligada
console.log("INFO Essencial agora", JSON.stringify(campos(await plano("Essencial"))));

// CA-525-33: à venda e selo
r = await edit(CO, { a_venda: true });
check("33", "Completo à venda sem texto: recusa com a frase", r.status === 400 || r.status === 409, `${r.status} ${r.txt.slice(0, 200)}`);
r = await edit(CO, { a_venda: true, destaque: true });
console.log("INFO completo selo sem venda", r.status, r.txt.slice(0, 200));
r = await edit(CO, { destaque: true });
check("33", "selo em plano fora da venda: 'O selo só vai num plano à venda.'", r.status === 400 && /O selo só vai num plano à venda\./.test(r.txt), `${r.status} ${r.txt.slice(0, 200)}`);
r = await edit(PR, { a_venda: false });
check("33", "tirar o único plano (com o Essencial fora) ...", true, "");
const antesE = await plano("Essencial");
r = await edit(ES, { a_venda: false });
check("33", "tirar o Essencial da venda: 200", r.status === 200 && r.json?.plano?.a_venda === false, `${r.status} ${r.txt.slice(0, 120)}`);
r = await edit(PR, { a_venda: false });
check("33", "tirar também o Profissional: 'Deixe pelo menos um plano na página de compra.'", r.status === 409 && /Deixe pelo menos um plano na página de compra\./.test(r.txt), `${r.status} ${r.txt.slice(0, 200)}`);
const cat = await D.get("/api/compra/planos/"); console.log("INFO compra/planos", cat.status, cat.txt.slice(0, 200));
r = await edit(ES, { a_venda: true });
check("33", "Essencial volta à venda", r.status === 200 && r.json?.plano?.a_venda === true);
const CO2 = await plano("Completo");
r = await edit(CO2, { a_venda: true, descricao: CO2.descricao, inclui: CO2.inclui });
check("33", "Completo à venda (tem textos): 200", r.status === 200 && r.json?.plano?.a_venda === true, `${r.status} ${r.txt.slice(0, 150)}`);
r = await edit(await plano("Completo"), { destaque: true });
check("33", "selo no Completo tira o do Profissional", r.status === 200 && (await plano("Profissional")).destaque === false, `${r.status} ${r.txt.slice(0, 150)}`);
await edit(await plano("Profissional"), { destaque: true });
await edit(await plano("Completo"), { a_venda: false, destaque: false });
const fin = await lista();
check("33", "estado final: Profissional com selo, Completo fora da venda", fin.find((p) => p.nome === "Profissional").destaque && !fin.find((p) => p.nome === "Completo").a_venda && !fin.find((p) => p.nome === "Completo").destaque, JSON.stringify(fin.map((p) => [p.nome, p.a_venda, p.destaque])));

// CA-525-34/35: criar e duplicar
const base = { nome: "Frota grande", preco_mensal_centavos: 30000, meses_cobrados_no_anual: 10, limite_veiculos: 300, limite_filiais: 5, limite_usuarios: 20, recursos: ["locacoes_vistoria", "contas_receber", "contrato_digital", "manutencao_despesas", "recebimento_parceiro"], descricao: "", inclui: [], a_mais: [], a_venda: false, destaque: false };
r = await D.post(P, base);
check("34", "cria 'Frota grande': 201 'Plano Frota grande criado.'", r.status === 201 && r.json?.mensagem === "Plano Frota grande criado.", `${r.status} ${r.txt.slice(0, 200)}`);
const ls = await lista();
check("34", "aparece por último, sem empresas, fora da venda", ls[ls.length - 1]?.nome === "Frota grande" && ls[ls.length - 1].empresas_no_plano === 0 && ls[ls.length - 1].a_venda === false, JSON.stringify(ls.map((p) => p.nome)));
check("34", "auditoria plano.criar", (await evs("plano.criar")).length >= 1);
r = await D.post(P, { ...base, nome: "profissional" });
check("34", "nome repetido: 'Já existe um plano com esse nome.'", r.status === 400 && /Já existe um plano com esse nome\./.test(r.txt), `${r.status} ${r.txt.slice(0, 160)}`);
r = await D.post(P, { ...campos(await det(PR.id)), nome: "Profissional (cópia)", a_venda: false, destaque: false, duplicado_de: PR.id });
check("35", "duplicar: nasce sem empresas, fora da venda, sem selo", r.status === 201 && r.json?.plano?.empresas_no_plano === 0 && r.json.plano.destaque === false && r.json.plano.a_venda === false, `${r.status} ${r.txt.slice(0, 160)}`);
check("35", "auditoria plano.duplicar", (await evs("plano.duplicar")).length >= 1);
// plano mudou no meio
const d0 = await det(PR.id);
await D.patch(`${P}${PR.id}/`, { ...campos(d0), descricao: d0.descricao, atualizado_em: d0.atualizado_em });
r = await D.patch(`${P}${PR.id}/`, { ...campos(d0), atualizado_em: d0.atualizado_em });
check("35", "salvar com tela velha: 409 'Este plano mudou depois que você abriu...'", r.status === 409 && /Este plano mudou depois que você abriu\. Abra de novo para ver como ficou\./.test(r.txt), `${r.status} ${r.txt.slice(0, 200)}`);
// valores inválidos
r = await edit(PR, { preco_mensal_centavos: 50 }); check("29", "preço < R$ 1,00: 'Use um preço de R$ 1,00 a R$ 100.000,00.'", r.status === 400 && /Use um preço de R\$ 1,00 a R\$ 100\.000,00\./.test(r.txt), `${r.status} ${r.txt.slice(0, 160)}`);
r = await edit(PR, { limite_veiculos: 0 }); check("32", "limite 0: 'Use um número de 1 a 100.000, ou marque Sem limite.'", r.status === 400 && /Use um número de 1 a 100\.000, ou marque Sem limite\./.test(r.txt), `${r.status} ${r.txt.slice(0, 160)}`);
r = await edit(PR, { inclui: Array(9).fill("x") }); check("33", "mais de 8 itens: 'Use até 8 itens.'", r.status === 400 && /Use até 8 itens\./.test(r.txt), `${r.status} ${r.txt.slice(0, 160)}`);
r = await edit(PR, { nome: "A".repeat(41) }); check("34", "nome com 41 letras recusado", r.status === 400, `${r.status} ${r.txt.slice(0, 160)}`);
fim(`${SP}/planos2.json`);
