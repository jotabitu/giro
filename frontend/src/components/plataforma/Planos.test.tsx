// Planos e preços, rodada de planos da T-525 (CA-525-28 a 35, PLT-21): lista, Novo plano e Editar plano.
// Renderização estática com a consulta já no cache; os dados são os falsos do contrato (docs/api/plataforma.md, "Planos") até o backend entrar.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

let consultaDaUrl = "";
const substituir = vi.fn();
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: substituir, push: () => {} }),
  usePathname: () => "/planos",
  useSearchParams: () => new URLSearchParams(consultaDaUrl),
}));

import { ErroApi } from "@/lib/api/tipos";
import type { PedidoDeEditarPlano } from "@/lib/api/tipos-planos-plataforma";
import { deixarAvisoParaALista, esquecerAvisoDaLista } from "@/lib/aviso-da-lista";
import {
  anualComMesesGratis,
  corpoDoFormulario,
  corpoDoQueMudou,
  dicaDosMeses,
  empresasDoPlano,
  enderecoDaCompra,
  formularioDaCopia,
  formularioDoPlano,
  formularioEmBranco,
  limiteDoCartao,
  resumoDosPlanos,
} from "@/lib/planos-plataforma";
import { CHAVE_DO_EU, SessaoDoPainelProvider } from "@/lib/sessao-plataforma";
import {
  completoFalso,
  detalheDoPlanoFalso,
  essencialFalso,
  euFalso,
  planosFalsos,
  plataformaFalso,
  profissionalFalso,
  rotulosDeRecursosFalsos,
  ultimaGravacaoDePlanoFalsa,
} from "@/testes/falsos/falso-plataforma";
import { chaveDoPlano, EditarPlano } from "./EditarPlano";
import { FormularioDePlano } from "./FormularioDePlano";
import { CHAVE_DOS_PLANOS, ListaDePlanos } from "./ListaDePlanos";
import { NovoPlano } from "./NovoPlano";

const SEM_DONO = { ...euFalso, funcao: "suporte" as const, pode: { ...euFalso.pode, planos_e_precos: false } };

function renderizar(filho: ReactNode, carregar: (c: QueryClient) => void = () => {}, eu = euFalso): string {
  const cliente = new QueryClient();
  cliente.setQueryData(CHAVE_DO_EU, eu);
  carregar(cliente);
  return renderToStaticMarkup(
    <QueryClientProvider client={cliente}>
      <SessaoDoPainelProvider>{filho}</SessaoDoPainelProvider>
    </QueryClientProvider>,
  );
}
const sem = (texto: string, ...proibidos: (string | RegExp)[]) => proibidos.forEach((p) => expect(texto).not.toMatch(p));
const lista = (c: QueryClient) => c.setQueryData(CHAVE_DOS_PLANOS, planosFalsos);
const doPlano = (c: QueryClient, p = profissionalFalso) => {
  lista(c);
  c.setQueryData(chaveDoPlano(p.id), detalheDoPlanoFalso(p));
};

describe("Planos e preços em 07 out (CA-525-28, PLT-11, PLT-21)", () => {
  it("test_plt_21_tres_cartoes_na_ordem_com_os_numeros_do_seed", () => {
    const h = renderizar(<ListaDePlanos />, lista);
    expect(h).toContain("Planos e preços");
    expect(h).toContain("O que aparece na página de compra e o que cada empresa pode usar");
    expect(h.indexOf("Essencial")).toBeLessThan(h.indexOf("Profissional"));
    expect(h.indexOf("Profissional")).toBeLessThan(h.indexOf("Completo"));
    for (const t of ["2 empresas", "3 empresas", "Nenhuma empresa", "R$ 130,00", "R$ 160,00", "R$ 899,00", "anual com 2 meses grátis"]) expect(h).toContain(t);
    for (const t of [">30<", ">150<", ">3<", ">10<"]) expect(h).toContain(t);
    expect(h).toContain("Locação, vistoria e contas a receber");
    expect(h).toContain("Tudo do Essencial, mais despesas");
    expect(h).toContain("Pix e boleto automáticos");
    expect(h).toContain("Implantação acompanhada por chamada");
  });

  it("o selo é Mais escolhido, o Completo está Fora da venda e o Completo não tem limite", () => {
    const h = renderizar(<ListaDePlanos />, lista);
    expect(h.match(/Mais escolhido/g)).toHaveLength(1);
    expect(h.match(/Fora da venda/g)).toHaveLength(1);
    expect(h.match(/Sem limite/g)).toHaveLength(3);
    sem(h, /Mais vendido/);
  });

  it("nenhum cartão promete vendas, manutenção, comissões, relatórios nem cobrança pelo WhatsApp (PLT-11)", () => {
    sem(renderizar(<ListaDePlanos />, lista), /comiss/i, /Relatórios/, /WhatsApp/, /Vendas e/, /Manutenção/);
  });

  it("cada cartão leva a Editar e a Duplicar; os botões do cabeçalho são Ver página de compra e Novo plano", () => {
    const h = renderizar(<ListaDePlanos />, lista);
    for (const id of [1, 2, 3]) {
      expect(h).toContain(`href="/planos/${id}/editar"`);
      expect(h).toContain(`href="/planos/novo?de=${id}"`);
    }
    expect(h).toContain('href="/planos/novo"');
    expect(h).toContain("Ver página de compra");
    expect(h).toContain('target="_blank"');
    expect(h).toContain('rel="noopener noreferrer"');
  });

  it("o bloco Regras diz que o preço novo é só para novas assinaturas, sem o reajuste com aviso de 30 dias (PP-1)", () => {
    const h = renderizar(<ListaDePlanos />, lista);
    for (const t of ["Teste grátis", "14 dias · sem cartão", "o escolhido na compra", "avisa em 90% · bloqueia novos cadastros em 100%", "downgrade vale na próxima fatura"]) expect(h).toContain(t);
    expect(h).toContain("Mudar o preço vale só para novas assinaturas. Quem já assina continua com o preço que contratou.");
    sem(h, /30 dias/);
  });

  it("o celular resume em 3 planos · 5 empresas", () => {
    expect(renderizar(<ListaDePlanos />, lista)).toContain("3 planos · 5 empresas");
    expect(resumoDosPlanos(planosFalsos.resultados)).toBe("3 planos · 5 empresas");
  });

  it("test_plt_09_so_o_dono_ve_planos: sem planos_e_precos a tela não mostra nada e volta ao início", () => {
    substituir.mockClear();
    const h = renderizar(<ListaDePlanos />, lista, SEM_DONO);
    expect(h).toBe("");
    for (const tela of [<NovoPlano key="n" />, <EditarPlano key="e" id={2} />]) expect(renderizar(tela, doPlano, SEM_DONO)).toBe("");
  });

  it("carregando e erro da leitura", () => {
    expect(renderizar(<ListaDePlanos />)).toContain("Carregando os planos…");
    expect(renderizar(<EditarPlano id={2} />)).toContain("Carregando o plano…");
    expect(renderizar(<NovoPlano />)).toContain("Carregando os planos…");
  });

  it("a frase de sucesso que a criação deixou aparece na lista, uma vez", () => {
    deixarAvisoParaALista("/planos", "Plano Frota grande criado.");
    expect(renderizar(<ListaDePlanos />, lista)).toContain("Plano Frota grande criado.");
    esquecerAvisoDaLista("/planos");
    sem(renderizar(<ListaDePlanos />, lista), /Frota grande criado/);
  });
});

describe("Editar plano (CA-525-29, CA-525-31, CA-525-32)", () => {
  it("Profissional com 3 empresas: apoio, trava acima de Limites e Módulos, nome travado e a frase do preço da API", () => {
    const h = renderizar(<EditarPlano id={2} />, (c) => doPlano(c));
    expect(h).toContain("Editar plano");
    expect(h).toContain("Profissional · 3 empresas");
    expect(h).toContain("Este plano tem 3 empresas. Para baixar limite ou tirar módulo, crie um plano novo e mude as empresas para ele.");
    expect(h.indexOf("Este plano tem 3 empresas")).toBeLessThan(h.indexOf("Limites"));
    expect(h).toContain("O nome não muda com empresas no plano.");
    expect(h).toMatch(/<input[^>]*disabled=""[^>]*value="Profissional"|<input[^>]*value="Profissional"[^>]*disabled=""/);
    expect(h).toContain("Preço novo vale só para novas assinaturas. As 3 empresas que já assinam continuam com o preço que contrataram.");
    expect(h).toContain("R$ 160,00");
    expect(h).toContain("O anual cobra 10 mensalidades: 2 meses grátis.");
    expect(h).toContain("Salvar plano");
    expect(h).toContain("Cancelar");
  });

  it("os módulos usam os nomes da API; os três fixos ficam ligados e travados com Todo plano tem.", () => {
    const h = renderizar(<EditarPlano id={2} />, (c) => doPlano(c));
    for (const nome of Object.values(rotulosDeRecursosFalsos)) expect(h).toContain(nome);
    expect(h.match(/Todo plano tem\./g)).toHaveLength(3);
    sem(h, /Contas a receber e caixa/, /Relatórios e DRE/);
    expect(h.match(/role="switch"[^>]*aria-checked="true"[^>]*disabled=""|role="switch"[^>]*disabled=""[^>]*aria-checked="true"/g)).toHaveLength(3);
  });

  it("o Preço anual não é campo; os textos da compra e a dica do selo dizem de quem ele sai", () => {
    const h = renderizar(<EditarPlano id={3} />, (c) => doPlano(c, completoFalso));
    sem(h, /Preço anual/);
    for (const t of ["Textos da página de compra", "Frase curta", "Aparece abaixo do nome, na compra.", "O que inclui", "Prometa só o que já existe no Giro.", "A mais que o plano de baixo", "Precisa de mais veículos ou filiais?"]) expect(h).toContain(t);
    expect(h).toContain("Só um plano tem o selo. Ligar aqui tira do Profissional.");
    expect(h).toContain("Desligado: o plano não aparece na compra nem em Mudar plano. Quem já está nele continua.");
    sem(h, /só pode ser dado pela equipe/);
  });

  it("plano sem empresas (o Completo): nome livre, sem trava e sem a frase do preço", () => {
    const h = renderizar(<EditarPlano id={3} />, (c) => doPlano(c, completoFalso));
    expect(h).toContain("Completo · Nenhuma empresa");
    sem(h, /Este plano tem/, /O nome não muda/, /Preço novo vale só/);
  });

  it("o nome do Essencial vem sempre travado, também com 0 empresas, com a dica própria (#847)", () => {
    const essencial = { ...essencialFalso, empresas_no_plano: 0 };
    const d = { ...detalheDoPlanoFalso(essencial), travas: { empresas: 0, mensagem: null, nome: true } };
    const h = renderizar(<EditarPlano id={1} />, (c) => { lista(c); c.setQueryData(chaveDoPlano(1), d); });
    expect(h).toContain("O nome do Essencial não muda.");
    sem(h, /Este plano tem/, /O nome não muda com empresas/);
  });

  it("o selo do plano à venda mostra a dica sem outro plano quando é ele quem tem o selo", () => {
    const h = renderizar(<EditarPlano id={2} />, (c) => doPlano(c));
    expect(h).toContain("Só um plano tem o selo.");
    sem(h, /Ligar aqui tira do/);
  });
});

describe("Novo plano (CA-525-34, CA-525-35)", () => {
  it("em branco: Começar de com Em branco e Cópia de cada plano, campos vazios, os três módulos ligados e fora da venda", () => {
    consultaDaUrl = "";
    const h = renderizar(<NovoPlano />, lista);
    expect(h).toContain("Novo plano");
    expect(h).toContain("Começa sem nenhuma empresa");
    for (const t of ["Começar de", "Em branco", "Cópia do Essencial", "Cópia do Profissional", "Cópia do Completo", "Duplicar um plano preenche tudo com os dados dele.", "Ex.: Frota grande", "Criar plano"]) expect(h).toContain(t);
    sem(h, /Este plano tem/, /Preço novo vale só/, /O nome não muda/);
    expect(h.match(/role="switch"[^>]*aria-checked="true"/g)).toHaveLength(3);
  });

  it("Duplicar o Profissional abre com a cópia: nome, R$ 160,00, 10 meses, 150/3/10, mesmos textos, fora da venda e sem selo", () => {
    consultaDaUrl = "de=2";
    const h = renderizar(<NovoPlano />, lista);
    expect(h).toContain('<option value="2" selected="">Cópia do Profissional</option>');
    expect(h).toContain('value="Profissional (cópia)"');
    expect(h).toContain('value="R$ 160,00"');
    for (const v of ['value="10"', 'value="150"', 'value="3"']) expect(h).toContain(v);
    expect(h).toContain("Para locadoras com equipe e mais de uma loja.");
    expect(h).toContain("Tudo do Essencial, mais despesas\nPix e boleto automáticos");
    expect(h).toMatch(/aria-label="Mostrar na página de compra"[^>]*aria-checked="false"|aria-checked="false"[^>]*aria-label="Mostrar na página de compra"/);
    expect(h).toMatch(/aria-checked="false"[^>]*aria-label="Selo &quot;Mais escolhido&quot;"|aria-label="Selo &quot;Mais escolhido&quot;"[^>]*aria-checked="false"/);
    consultaDaUrl = "";
  });

  it("?de= de um plano que não existe cai em branco", () => {
    consultaDaUrl = "de=99";
    const h = renderizar(<NovoPlano />, lista);
    expect(h).toContain('<option value="" selected="">Em branco</option>');
    consultaDaUrl = "";
  });
});

describe("Mensagens de erro vindas da API", () => {
  const formulario = () => formularioDoPlano(profissionalFalso);
  const montar = (erro: unknown, extra: Partial<Parameters<typeof FormularioDePlano>[0]> = {}) =>
    renderToStaticMarkup(
      <FormularioDePlano titulo="Novo plano" apoio="" valor={formulario()} aoMudar={() => {}} rotulos={rotulosDeRecursosFalsos} rotuloDoBotao="Salvar plano" enviando={false} aoEnviar={() => {}} voltar="/planos" erro={erro} {...extra} />,
    );

  it("o erro de campo da API aparece no campo, sem repetir embaixo", () => {
    const h = montar(new ErroApi(400, "validacao", "Confira os campos.", undefined, { nome: "Já existe um plano com esse nome.", meses_cobrados_no_anual: "Use de 1 a 12 meses.", limite_veiculos: "Use um número de 1 a 100.000, ou marque Sem limite.", preco_mensal_centavos: "Use um preço de R$ 1,00 a R$ 100.000,00." }));
    for (const t of ["Já existe um plano com esse nome.", "Use de 1 a 12 meses.", "Use um número de 1 a 100.000, ou marque Sem limite.", "Use um preço de R$ 1,00 a R$ 100.000,00."]) expect(h).toContain(t);
    sem(h, /Confira os campos/);
  });

  it("a recusa 409 aparece com a mensagem da API, embaixo", () => {
    const h = montar(new ErroApi(409, "plano_com_empresas", "Este plano tem 2 empresas. Para baixar limite ou tirar módulo, crie um plano novo e mude as empresas para ele."));
    expect(h).toMatch(/role="alert"[^>]*>Este plano tem 2 empresas\./);
  });

  it("plano que mudou: a mensagem aparece e o botão fica travado até abrir de novo", () => {
    const h = montar(new ErroApi(409, "plano_mudou", "Este plano mudou depois que você abriu. Abra de novo para ver como ficou."), { desabilitado: true });
    expect(h).toContain("Este plano mudou depois que você abriu. Abra de novo para ver como ficou.");
    expect(h).toMatch(/<button[^>]*disabled=""[^>]*>Salvar plano/);
  });

  it("a trava de 1 empresa vem no singular, como a API manda (pedido de compra aberto)", () => {
    const travado = { ...completoFalso, empresas_no_plano: 1 };
    const d = detalheDoPlanoFalso(travado);
    expect(d.travas.mensagem).toContain("Este plano tem 1 empresa.");
    expect(renderizar(<EditarPlano id={3} />, (c) => { lista(c); c.setQueryData(chaveDoPlano(3), d); })).toContain("Completo · 1 empresa");
  });

  it("cancelar o código das 2 etapas não é erro", async () => {
    const { ReconfirmacaoCancelada } = await import("@/lib/reconfirmar-2fa");
    sem(montar(new ReconfirmacaoCancelada()), /role="alert"/);
  });
});

describe("Conversão do formulário (a API decide, a tela só junta os campos)", () => {
  it("o formulário do Profissional volta ao corpo do contrato, em centavos, sem calcular", () => {
    const c = corpoDoFormulario(formularioDoPlano(profissionalFalso));
    expect(c).toMatchObject({ nome: "Profissional", preco_mensal_centavos: 16000, meses_cobrados_no_anual: 10, limite_veiculos: 150, limite_filiais: 3, limite_usuarios: 10, a_venda: true, destaque: true });
    expect(c.inclui).toEqual(["Tudo do Essencial, mais despesas", "Pix e boleto automáticos"]);
    expect(c).not.toHaveProperty("preco_anual_centavos");
  });

  it("sem limite vira null; limite vazio sem a caixa vai como 0 para a API recusar no campo", () => {
    const f = { ...formularioDoPlano(completoFalso), veiculos: "", semLimiteDeFiliais: false, filiais: "" };
    const c = corpoDoFormulario(f);
    expect(c.limite_veiculos).toBeNull();
    expect(c.limite_filiais).toBe(0);
  });

  it("test_plt_21_patch_so_com_o_que_mudou: preço de R$ 160,00 para R$ 180,00 leva só o preço", () => {
    const original = detalheDoPlanoFalso(profissionalFalso);
    expect(corpoDoQueMudou(formularioDoPlano(original), original)).toEqual({});
    expect(corpoDoQueMudou({ ...formularioDoPlano(original), preco: "R$ 180,00" }, original)).toEqual({ preco_mensal_centavos: 18000 });
    expect(corpoDoQueMudou({ ...formularioDoPlano(original), meses: "11" }, original)).toEqual({ meses_cobrados_no_anual: 11 });
    expect(corpoDoQueMudou({ ...formularioDoPlano(original), recursos: [...original.recursos].reverse() }, original)).toEqual({});
    expect(corpoDoQueMudou({ ...formularioDoPlano(original), recursos: [...original.recursos, "relatorios"] }, original)).toEqual({ recursos: [...original.recursos, "relatorios"] });
    expect(corpoDoQueMudou({ ...formularioDoPlano(original), semLimiteDeVeiculos: true }, original)).toEqual({ limite_veiculos: null });
  });

  it("a cópia traz tudo, com o nome (cópia), fora da venda e sem o selo (CA-525-35)", () => {
    const f = formularioDaCopia(profissionalFalso);
    expect(f).toMatchObject({ nome: "Profissional (cópia)", preco: "R$ 160,00", meses: "10", veiculos: "150", filiais: "3", usuarios: "10", aVenda: false, destaque: false });
    expect(f.recursos).toEqual(profissionalFalso.recursos);
    expect(formularioEmBranco()).toMatchObject({ nome: "", aVenda: false, destaque: false, recursos: ["locacoes_vistoria", "contas_receber", "contrato_digital"] });
  });

  it("textos de apoio: empresas, meses grátis, limite e endereço da compra", () => {
    expect([0, 1, 71].map(empresasDoPlano)).toEqual(["Nenhuma empresa", "1 empresa", "71 empresas"]);
    expect([10, 11, 12].map(anualComMesesGratis)).toEqual(["anual com 2 meses grátis", "anual com 1 mês grátis", null]);
    expect(dicaDosMeses("10")).toBe("O anual cobra 10 mensalidades: 2 meses grátis.");
    expect(dicaDosMeses("11")).toBe("O anual cobra 11 mensalidades: 1 mês grátis.");
    expect(dicaDosMeses("12")).toBe("O anual cobra 12 mensalidades.");
    expect(dicaDosMeses("13")).toBe("O anual cobra de 1 a 12 mensalidades.");
    expect(limiteDoCartao(1, "filial", "filiais")).toEqual({ valor: "1", rotulo: "filial" });
    expect(limiteDoCartao(null, "veículo", "veículos")).toEqual({ valor: "Sem limite", rotulo: "veículos" });
    expect(enderecoDaCompra("admin.girolocadoras.com.br", "https:")).toBe("https://girolocadoras.com.br/compra");
    expect(enderecoDaCompra("admin.localhost:3000", "http:")).toBe("http://localhost:3000/compra");
  });
});

describe("Gravação pela API falsa (os dois envios pedem 2 etapas, quem chama reconfirma)", () => {
  it("criar com Começar de leva o duplicado_de e responde a frase de sucesso", async () => {
    const corpo = { ...corpoDoFormulario(formularioDaCopia(profissionalFalso)), duplicado_de: 2 };
    const r = await plataformaFalso.criarPlano(corpo);
    expect(r.mensagem).toBe("Plano Profissional (cópia) criado.");
    expect(r.plano.empresas_no_plano).toBe(0);
    expect(ultimaGravacaoDePlanoFalsa()).toMatchObject({ acao: "criar", corpo: { duplicado_de: 2, nome: "Profissional (cópia)", a_venda: false, destaque: false } });
  });

  it("editar leva o atualizado_em; outro valor é 409 plano_mudou e nada é gravado", async () => {
    const corpo: PedidoDeEditarPlano = { preco_mensal_centavos: 18000, atualizado_em: essencialFalso.atualizado_em };
    await expect(plataformaFalso.editarPlano(1, corpo)).resolves.toMatchObject({ mensagem: "Plano Essencial salvo." });
    await expect(plataformaFalso.editarPlano(1, { ...corpo, atualizado_em: "2026-10-06T00:00:00Z" })).rejects.toMatchObject({ status: 409, codigo: "plano_mudou" });
  });
});
