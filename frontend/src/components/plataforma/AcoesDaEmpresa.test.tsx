// Ações sobre a empresa, leva 2 (T-525, CA-525-12 a 21): estender teste, suspender, mudar plano, reativar e criar empresa.
// Renderização estática com a consulta já no cache; os dados são os falsos do contrato (docs/api/plataforma.md) até o backend entrar.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: () => {}, push: () => {} }),
  usePathname: () => "/",
  useSearchParams: () => new URLSearchParams(""),
}));

import {
  detalheComAcoesFalso,
  detalheFalso,
  detalheSuspensoFalso,
  euFalso,
  listaDeEmpresasFalsa,
  opcoesDeEstenderTesteFalsas,
  opcoesDeMudarPlanoFalsas,
  opcoesDeSuspenderFalsas,
  plataformaFalso,
  simulacaoDeCicloFalsa,
  ultimaAcaoDeEmpresaFalsa,
} from "@/testes/falsos/falso-plataforma";
import { limparAvisoDoDetalhe, guardarAvisoDoDetalhe, verAvisoDoDetalhe } from "@/lib/aviso-do-detalhe";
import { CHAVE_DO_EU, SessaoDoPainelProvider } from "@/lib/sessao-plataforma";
import { limitesDoPlano, precoNoCiclo } from "@/lib/painel-plataforma";
import { dinheiro } from "@/lib/formatos";
import { CriarEmpresa } from "./CriarEmpresa";
import { DetalheEmpresa } from "./DetalheEmpresa";
import { EstenderTeste } from "./EstenderTeste";
import { ListaEmpresas } from "./ListaEmpresas";
import { MudarPlano } from "./MudarPlano";
import { SuspenderEmpresa } from "./SuspenderEmpresa";

const ID = 12;
const euDoDono = euFalso;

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
const detalhe = (c: QueryClient, d = detalheComAcoesFalso) => c.setQueryData(["plataforma", "empresa", ID], d);

describe("Botões do detalhe pelas acoes da API (PLT-09)", () => {
  const com = (d = detalheComAcoesFalso) => renderizar(<DetalheEmpresa id={ID} />, (c) => detalhe(c, d));

  it("o Dono em uma empresa em teste vê suporte, estender, mudar plano e suspender, com os links das páginas", () => {
    const h = com();
    for (const href of [`/empresas/${ID}/suporte`, `/empresas/${ID}/estender-teste`, `/empresas/${ID}/mudar-plano`, `/empresas/${ID}/suspender`]) expect(h).toContain(`href="${href}"`);
    expect(h).toContain("Estender teste");
    expect(h).toContain("Mudar plano");
    sem(h, />Reativar</);
  });

  it("a suspensa mostra Reativar e a faixa do motivo, e não mostra Suspender nem Estender", () => {
    const h = com(detalheSuspenso());
    expect(h).toContain("Reativar");
    expect(h).toContain("Uso indevido");
    expect(h).toContain("desde 28/10/2026");
    sem(h, /\/suspender"/, /\/estender-teste"/, /\/mudar-plano"/);
  });

  it("com tudo false (função sem permissão ou empresa apagada) não sobra botão de ação, só o menu fechado", () => {
    const h = com({ ...detalheFalso, acoes: { entrar_como_suporte: false, estender_teste: false, mudar_plano: false, suspender: false, reativar: false } });
    sem(h, /Estender teste/, /Mudar plano/, /Suspender/, /Reativar/, /Entrar como suporte/, />Ações</);
  });

  it("o celular tem o botão Ações e o menu leva só as ações que a API mandou, sem Chamados (PLT-07)", () => {
    const h = com();
    expect(h).toContain("Ações");
    sem(h, /Chamados da empresa/);
  });

  it("a frase da ação que acabou de rodar aparece uma vez no detalhe", () => {
    guardarAvisoDoDetalhe("Teste estendido até 28 out.");
    expect(com()).toContain("Teste estendido até 28 out.");
    limparAvisoDoDetalhe();
    expect(verAvisoDoDetalhe()).toBeNull();
    sem(com(), /Teste estendido até/);
  });
});

function detalheSuspenso() {
  return detalheSuspensoFalso;
}

describe("Estender teste (CA-525-18, PLT-18)", () => {
  const pagina = () =>
    renderizar(<EstenderTeste id={ID} />, (c) => {
      detalhe(c);
      c.setQueryData(["plataforma", "empresa", ID, "estender-teste"], opcoesDeEstenderTesteFalsas);
    });

  it("as opções, as datas e a 1ª fatura vêm da API", () => {
    const h = pagina();
    expect(h).toContain("+ 3 dias");
    expect(h).toContain("até 24 out");
    expect(h).toContain("+ 7 dias");
    expect(h).toContain("até 28 out");
    expect(h).toContain("+ 14 dias");
    expect(h).toContain("até 04 nov");
    expect(h).toContain("Novo fim do teste");
    expect(h).toContain("29 out · R$ 160,00");
    expect(h).toContain("Estender 7 dias");
  });

  it("tem motivo da lista da API, detalhe e os avisos do contrato", () => {
    const h = pagina();
    for (const m of ["Implantação parada", "Esperando dados do sistema antigo", "Pedido comercial", "Problema no Giro"]) expect(h).toContain(m);
    expect(h).toContain("Para a equipe. Não vai no e-mail.");
    expect(h).toContain("Os administradores recebem um e-mail com o novo prazo. Fica registrado na auditoria.");
    expect(h).toContain("Moto Rápida · teste até 21 out");
  });

  it("envia dias, motivo e detalhe; a API devolve o detalhe novo", async () => {
    await plataformaFalso.estenderTeste(ID, { dias: 7, motivo: "esperando_dados", detalhe: "Esperando a planilha." });
    expect(ultimaAcaoDeEmpresaFalsa()).toEqual({ acao: "estender-teste", id: ID, corpo: { dias: 7, motivo: "esperando_dados", detalhe: "Esperando a planilha." } });
  });
});

describe("Suspender empresa (CA-525-19, PLT-17)", () => {
  const pagina = () =>
    renderizar(<SuspenderEmpresa id={ID} />, (c) => {
      detalhe(c);
      c.setQueryData(["plataforma", "empresa", ID, "suspender"], opcoesDeSuspenderFalsas);
    });

  it("mostra só os motivos que a API manda, sem Pedido do cliente nem a caixa de e-mail e WhatsApp", () => {
    const h = pagina();
    expect(h).toContain("Uso indevido");
    expect(h).toContain("A empresa só volta por Reativar.");
    sem(h, /Pedido do cliente/, /Avisar/, /WhatsApp/, /Só Dono e Financeiro/);
    expect(h).toContain("A empresa passa a só ver e exportar os dados");
    expect(h).toContain("Digite o nome da empresa para confirmar");
    expect(h).toContain("Os administradores recebem um e-mail com o motivo.");
  });

  it("o botão fica desligado enquanto o nome não é digitado", () => {
    expect(pagina()).toMatch(/<button[^>]*disabled[^>]*>Suspender empresa<\/button>/);
  });

  it("o botão de confirmar usa a variante crítica", () => {
    expect(pagina()).toContain("wl-btn wl-btn--critical");
  });

  it("nome digitado errado volta a recusa da API", async () => {
    await expect(plataformaFalso.suspender(ID, { motivo: "uso_indevido", detalhe: "x", nome_confirmacao: "Outra" })).rejects.toMatchObject({ codigo: "nome_nao_confere", message: "O nome digitado não confere com o nome da empresa." });
  });
});

describe("Mudar plano ou ciclo (CA-525-14 a 17, PLT-04)", () => {
  const pagina = (extra: (c: QueryClient) => void = () => {}) =>
    renderizar(<MudarPlano id={ID} />, (c) => {
      detalhe(c);
      c.setQueryData(["plataforma", "empresa", ID, "mudar-plano"], opcoesDeMudarPlanoFalsas);
      extra(c);
    });

  it("o plano que não cabe mostra o texto da API e não pode ser escolhido; o atual vem marcado", () => {
    const h = pagina();
    expect(h).toContain("Não cabe: 86 veículos para um limite de 30.");
    expect(h).toMatch(/<button[^>]*role="radio"[^>]*disabled[^>]*>.*?Essencial/s);
    expect(h).toContain("Plano atual · R$ 160,00 por mês");
    expect(h).toContain("150 veículos · 3 filiais · 10 usuários");
  });

  it("tem o seletor de ciclo e a linha de e-mail, sem a lista de motivos nem a caixa de aviso", () => {
    const h = pagina();
    expect(h).toContain("Mensal");
    expect(h).toContain("Anual");
    expect(h).toContain("Ciclo atual");
    expect(h).toContain("Os administradores recebem um e-mail com a mudança.");
    expect(h).toContain("Por que a mudança. Fica na auditoria.");
    sem(h, /Pedido do cliente/, /Passou do limite/, /Oferta de retenção/, /Avisar a administradora/);
  });

  it("o cartão Anual diz quantas mensalidades pagam 12 meses, com os números da API", () => {
    const h = pagina();
    expect(h).toContain("10 mensalidades pagam 12 meses · R$ 1.600,00 por ano");
    expect(h).toContain("Ciclo atual · R$ 160,00 por mês");
  });

  it("test_plt_04_ciclo_atual_nao_leva_o_preco_do_plano_escolhido", () => {
    const outro = pagina((c) => {
      c.setQueryData(["plataforma", "empresa", ID, "mudar-plano"], { ...opcoesDeMudarPlanoFalsas, atual: { ...opcoesDeMudarPlanoFalsas.atual, plano: { ...opcoesDeMudarPlanoFalsas.atual.plano, id: 1 } } });
    });
    // Sem plano escolhido igual ao atual, o cartão do ciclo atual não afirma o preço do plano escolhido como "Ciclo atual".
    expect(outro).not.toContain("Ciclo atual · R$ 160,00");
  });

  it("o aviso do estado vem da API", () => {
    expect(pagina()).toContain("A empresa está em teste: o plano muda agora, sem cobrança. A 1ª fatura já vem com o valor novo.");
  });

  it("a simulação (Hoje, Depois e o texto do caso) é a que a API mandou, sem conta na tela", () => {
    const anual = { ...opcoesDeMudarPlanoFalsas, ciclo_agendado: { plano: { id: 2, nome: "Profissional" }, ciclo: "anual" as const, vale_em: "2026-11-22", texto: "Ciclo anual agendado a partir de 22 nov." } };
    const h = pagina((c) => {
      c.setQueryData(["plataforma", "empresa", ID, "mudar-plano"], anual);
      c.setQueryData(["plataforma", "empresa", ID, "mudar-plano", "simular", 2, "anual"], simulacaoDeCicloFalsa);
    });
    expect(h).toContain("Hoje");
    expect(h).toContain("R$ 160,00 por mês");
    expect(h).toContain("Depois");
    expect(h).toContain("R$ 1.600,00 por ano");
    expect(h).toContain("O plano Profissional anual vale a partir de 22 nov.");
    expect(h).toContain("Mudar para o anual");
  });

  it("com ciclo agendado, a tela abre no ciclo agendado e mostra o texto", () => {
    const h = pagina((c) =>
      c.setQueryData(["plataforma", "empresa", ID, "mudar-plano"], {
        ...opcoesDeMudarPlanoFalsas,
        ciclo_agendado: { plano: { id: 2, nome: "Profissional" }, ciclo: "anual", vale_em: "2026-11-22", texto: "Ciclo anual agendado a partir de 22 nov." },
      }),
    );
    expect(h).toContain("Ciclo anual agendado a partir de 22 nov.");
    expect(h).toMatch(/aria-checked="true"[^>]*>(?:(?!<button).)*?Anual/s);
  });

  it("o corpo do POST leva o valor do simular em confirmar_valor_centavos", async () => {
    await plataformaFalso.mudarPlano(ID, { plano_id: 2, ciclo: "anual", motivo: "Pediu o anual.", confirmar_valor_centavos: 0 });
    expect(ultimaAcaoDeEmpresaFalsa()?.corpo).toEqual({ plano_id: 2, ciclo: "anual", motivo: "Pediu o anual.", confirmar_valor_centavos: 0 });
  });

  it("limites e preço no ciclo são só formatação do que a API mandou", () => {
    expect(limitesDoPlano({ veiculos: 1, filiais: null, usuarios: 3 })).toBe("1 veículo · sem limite de filiais · 3 usuários");
    expect(precoNoCiclo(160000, "anual", dinheiro)).toBe("R$ 1.600,00 por ano");
  });
});

describe("Criar empresa (CA-525-12 e 13, PLT-01, PLT-16)", () => {
  const planos = [
    { id: 1, nome: "Essencial", preco_mensal_centavos: 13000, preco_anual_centavos: 130000, limite_veiculos: 30, limite_filiais: 1, limite_usuarios: 3, a_venda: true },
    { id: 2, nome: "Profissional", preco_mensal_centavos: 16000, preco_anual_centavos: 160000, limite_veiculos: 150, limite_filiais: 3, limite_usuarios: 10, a_venda: true },
    { id: 3, nome: "Completo", preco_mensal_centavos: 89900, preco_anual_centavos: 899000, limite_veiculos: null, limite_filiais: null, limite_usuarios: null, a_venda: false },
  ];
  const pagina = () => renderizar(<CriarEmpresa />, (c) => c.setQueryData(["plataforma", "planos"], planos), euDoDono);

  it("tem as três seções, os campos e o aceite do WhatsApp, e só os planos à venda", () => {
    const h = pagina();
    for (const t of ["1 · Empresa", "2 · Responsável", "3 · Plano", "Razão social", "Nome fantasia", "CNPJ", "Cidade", "UF", "Endereço no Giro", "E-mail", "Celular", "Aceita mensagens pelo WhatsApp"]) expect(h).toContain(t);
    expect(h).toContain("Essencial");
    expect(h).toContain("Profissional");
    sem(h, /Completo/);
  });

  it("os textos fixos do contrato: apoio, teste de 14 dias e o convite; sem a caixa do teste grátis", () => {
    const h = pagina();
    expect(h).toContain("Para venda feita pela equipe. Quem compra pelo site não passa por aqui.");
    expect(h).toContain("Teste grátis de 14 dias, sem cartão. A 1ª fatura vence no dia seguinte ao fim do teste.");
    expect(h).toContain("recebe um e-mail para criar a senha e seguir o assistente.");
    expect(h).toContain("Criar e enviar convite");
    sem(h, /Começar com teste grátis/);
  });

  it("mostra o preço no ciclo e os limites que a API mandou", () => {
    const h = pagina();
    expect(h).toContain("R$ 130,00 por mês · 30 veículos · 1 filial · 3 usuários");
    expect(h).toContain("Mensal");
    expect(h).toContain("Anual");
  });

  it("os cartões do ciclo têm a segunda linha: uma fatura por mês e as mensalidades do anual, com o preço da API", () => {
    const comMeses = planos.map((p) => ({ ...p, meses_cobrados_no_anual: 10 }));
    const h = renderizar(<CriarEmpresa />, (c) => c.setQueryData(["plataforma", "planos"], comMeses), euDoDono);
    expect(h).toContain("Uma fatura por mês");
    expect(h).toContain("10 mensalidades pagam 12 meses · R$ 1.300,00 por ano");
  });

  it("quem não tem criar_empresa não vê a página nem o botão na lista", () => {
    expect(renderizar(<CriarEmpresa />, () => {}, { ...euFalso, pode: { ...euFalso.pode, criar_empresa: false } })).toBe("");
    const lista = (eu: typeof euFalso) => renderizar(<ListaEmpresas />, (c) => c.setQueryData(["plataforma", "empresas", {}], listaDeEmpresasFalsa), eu);
    sem(lista({ ...euFalso, pode: { ...euFalso.pode, criar_empresa: false } }), /Criar empresa/);
    expect(lista(euDoDono)).toContain('href="/empresas/nova"');
  });

  it("as recusas da API: CNPJ em uso, endereço em uso e CNPJ de quem já foi cliente", async () => {
    expect(await plataformaFalso.checarCnpjDaNovaEmpresa("12345678000195")).toMatchObject({ pode_comprar: false, mensagem: "Este CNPJ já tem uma assinatura no Giro. Para voltar, fale com a equipe Giro." });
    expect(await plataformaFalso.checarCnpjDaNovaEmpresa("98765432000110")).toMatchObject({ pode_comprar: true, teste_gratis: false, aviso: "Este CNPJ já usou o teste grátis. A 1ª fatura vence hoje." });
    expect(await plataformaFalso.checarEnderecoDaNovaEmpresa({ subdominio: "motorapida" })).toMatchObject({ disponivel: false, mensagem: "Este endereço já está em uso. Escolha outro." });
  });

  it("o pedido não manda origem, quem pediu nem situação do CNPJ (a API decide)", async () => {
    await plataformaFalso.criarEmpresa({ razao_social: "Motos Litoral Ltda", nome_exibicao: "Motos Litoral", cnpj: "11222333000181", subdominio: "motoslitoral", plano_id: 2, ciclo: "mensal", administrador: { nome: "Fernanda Lima", email: "fernanda@motoslitoral.com.br", celular: "84997312088", aceita_whatsapp: true } });
    const corpo = ultimaAcaoDeEmpresaFalsa()?.corpo as Record<string, unknown>;
    for (const proibido of ["origem", "solicitado_por", "solicitado_verificado_em", "situacao_cnpj", "forma_pagamento", "aceite_termos"]) expect(corpo).not.toHaveProperty(proibido);
    expect(corpo).toMatchObject({ plano_id: 2, ciclo: "mensal", administrador: { aceita_whatsapp: true } });
  });
});
