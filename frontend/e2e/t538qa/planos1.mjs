import { carregar, check, fim, SP } from "./lib.mjs";
const c = carregar();
const D = c.dono;
let r = await D.get("/api/plataforma/planos/");
const ps = r.json?.resultados ?? [];
console.log("INFO planos", r.status, JSON.stringify(ps.map((p) => [p.id, p.nome, p.a_venda, p.destaque, p.preco_mensal_centavos, p.meses_cobrados_no_anual, p.preco_anual_centavos, p.limite_veiculos, p.limite_filiais, p.limite_usuarios, p.empresas_no_plano])));
const por = Object.fromEntries(ps.map((p) => [p.nome, p]));
check("28", "ordem Essencial, Profissional, Completo", ps.map((p) => p.nome).join() === "Essencial,Profissional,Completo", ps.map((p) => p.nome).join());
check("28", "Essencial: 2 empresas, R$ 130,00, 30/1/3", por.Essencial?.empresas_no_plano === 2 && por.Essencial.preco_mensal_centavos === 13000 && por.Essencial.limite_veiculos === 30 && por.Essencial.limite_filiais === 1 && por.Essencial.limite_usuarios === 3, JSON.stringify(por.Essencial));
check("28", "Profissional: 3 empresas, R$ 160,00, 150/3/10, selo", por.Profissional?.empresas_no_plano === 3 && por.Profissional.preco_mensal_centavos === 16000 && por.Profissional.limite_veiculos === 150 && por.Profissional.destaque === true, JSON.stringify(por.Profissional));
check("28", "Completo: nenhuma empresa, R$ 899,00, sem limite, fora da venda", por.Completo?.empresas_no_plano === 0 && por.Completo.preco_mensal_centavos === 89900 && por.Completo.limite_veiculos === null && por.Completo.a_venda === false, JSON.stringify(por.Completo));
check("28", "anual = 10 mensalidades", por.Profissional?.preco_anual_centavos === 160000 && por.Essencial?.preco_anual_centavos === 130000);
check("28", "só o Profissional tem o selo", ps.filter((p) => p.destaque).map((p) => p.nome).join() === "Profissional");
for (const p of ps) console.log("INFO", p.nome, "inclui:", JSON.stringify(p.inclui), "| descricao:", p.descricao, "| recursos:", JSON.stringify(p.recursos));
const proibido = /vendas|manuten|comiss|relat|whatsapp/i;
check("28", "nenhum cartão promete vendas, manutenção, comissões, relatórios ou WhatsApp (PLT-11)", ps.every((p) => !proibido.test(JSON.stringify([p.inclui, p.descricao]))) , JSON.stringify(ps.map((p) => [p.nome, p.inclui, p.descricao])).slice(0, 600));
console.log("INFO rotulos", JSON.stringify(r.json?.rotulos_recursos));
// detalhe com travas
for (const p of ps) { const d = await D.get(`/api/plataforma/planos/${p.id}/`); console.log("INFO detalhe", p.nome, d.status, JSON.stringify(d.json?.travas), JSON.stringify(d.json?.mensagem_do_preco)); }
// outras funções: sem o Dono
fim(`${SP}/planos1.json`);
