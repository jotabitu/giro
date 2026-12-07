// Cobrança das assinaturas e Cancelamentos, leva 2 (T-525, CA-525-22 a 27, PLT-14, PLT-19, PLT-06, PLT-10).
// Renderização estática com a consulta já no cache; os dados são os falsos do contrato (docs/api/plataforma.md) até o backend entrar.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: () => {}, push: () => {} }),
  usePathname: () => "/cobranca",
  useSearchParams: () => new URLSearchParams(""),
}));

import {
  cancelamentosComCasosFalsos,
  cancelamentosVaziosFalsos,
  cobrancaDaFaturaFalsa,
  detalheDaFaturaAtrasadaFalso,
  detalheDaFaturaPagaFalso,
  euFalso,
  faturaPagaFalsa,
  faturasFalsas,
  faturasSemAtrasadasFalsas,
  loteFalso,
  loteVazioFalso,
  plataformaFalso,
  ultimaAcaoDeEmpresaFalsa,
  ultimaCobrancaFalsa,
} from "@/testes/falsos/falso-plataforma";
import { CHAVE_DO_EU, SessaoDoPainelProvider } from "@/lib/sessao-plataforma";
import { Cancelamentos, mesesDoSeletor } from "./Cancelamentos";
import { CobrarAtrasadas, frasesDasIgnoradas } from "./CobrarAtrasadas";
import { CobrarFatura, linhasDeCanais } from "./CobrarFatura";
import { DetalheDaFatura } from "./DetalheDaFatura";
import { ListaCobranca } from "./ListaCobranca";

function renderizar(filho: ReactNode, carregar: (c: QueryClient) => void = () => {}): string {
  const cliente = new QueryClient();
  cliente.setQueryData(CHAVE_DO_EU, euFalso);
  carregar(cliente);
  return renderToStaticMarkup(
    <QueryClientProvider client={cliente}>
      <SessaoDoPainelProvider>{filho}</SessaoDoPainelProvider>
    </QueryClientProvider>,
  );
}
const sem = (texto: string, ...proibidos: (string | RegExp)[]) => proibidos.forEach((p) => expect(texto).not.toMatch(p));
const lista = (d = faturasFalsas) => (c: QueryClient) => c.setQueryData(["plataforma", "faturas", { aba: "todas" }], d);

describe("Cobrança das assinaturas em 07 out (CA-525-22, PLT-14)", () => {
  it("test_plt_14_cartoes_abas_e_linhas_do_seed", () => {
    const h = renderizar(<ListaCobranca />, lista());
    expect(h).toContain("Cobrança das assinaturas");
    expect(h).toContain("Faturas de outubro");
    expect(h).toContain("Vencem em outubro, mais as atrasadas de qualquer mês · cobradas pelo Asaas");
    expect(h).toContain("Recebido em outubro");
    expect(h).toContain("R$ 0,00");
    expect(h).toContain("0 de 4 faturas");
    expect(h).toContain("ainda no prazo");
    expect(h).toContain("nenhuma recusa");
    for (const aba of ["Todas 4", "Atrasadas 1", "Em aberto 3", "Pagas 0"]) expect(h).toContain(aba);
    for (const t of ["Roda Vida Locações", "Estrada Fácil Aluguel", "Vento Sul Veículos", "Moto Rápida", "6 dias atrasada", "Vence em 8 dias", "vence 01 out"]) expect(h).toContain(t);
    expect(h.indexOf("Roda Vida")).toBeLessThan(h.indexOf("Estrada Fácil"));
  });

  it("a atrasada tem o selo âmbar, as empresas têm avatar colorido e o celular tem um cartão escuro só", () => {
    const h = renderizar(<ListaCobranca />, lista());
    expect(h).toMatch(/wl-badge--warning[^>]*>6 dias atrasada/);
    sem(h, /wl-badge--critical[^>]*>6 dias/);
    expect(h).toContain("background:#9a3412");
    expect(h).toContain('aria-label="Recebido em outubro"');
    expect(h).toContain("0 de 4 faturas · 3 em aberto · 1 atrasada");
  });

  it("toda fatura com acoes.cobrar tem Cobrar, a atrasada em destaque; sem Exportar nem Editar régua", () => {
    const h = renderizar(<ListaCobranca />, lista());
    expect(h.match(/aria-label="Cobrar FAT-0003 de Roda Vida Locações"/g)).toHaveLength(2); // tabela e cartão do celular
    expect(h).toContain('href="/cobranca/3/cobrar"');
    expect(h).toContain('aria-label="Cobrar FAT-0001 de Moto Rápida"');
    expect(h).toMatch(/wl-btn--solid wl-btn--sm"[^>]*>Cobrar|aria-label="Cobrar FAT-0003[^>]*class="wl-btn wl-btn--solid/);
    sem(h, /Exportar/, /Editar régua/, /aria-label="Ver FAT-0001/);
  });

  it("a paga tem Recibo; a régua traz os cinco marcos só para ler", () => {
    const h = renderizar(<ListaCobranca />, lista({ ...faturasFalsas, resultados: [faturaPagaFalsa] }));
    expect(h).toContain('aria-label="Recibo de FAT-0002 de Pedalada Motos"');
    expect(h).toContain("Paga em 17 set");
    for (const m of ["D-3", "D0", "D+3", "D+7", "D+15", "Aviso de suspensão"]) expect(h).toContain(m);
  });

  it("Cobrar todas atrasadas só aparece com alguma atrasada, e leva à página do lote", () => {
    expect(renderizar(<ListaCobranca />, lista())).toContain('href="/cobranca/cobrar-atrasadas"');
    sem(renderizar(<ListaCobranca />, lista(faturasSemAtrasadasFalsas)), /Cobrar todas atrasadas/);
  });

  it("a linha de 'suspendem em 3 dias' só entra quando a API manda", () => {
    const com = { ...faturasFalsas, resumo: { ...faturasFalsas.resumo, suspendem_em_3_dias: 1, cartao_recusado: 2, nova_tentativa_amanha: 2 } };
    const h = renderizar(<ListaCobranca />, lista(com));
    expect(h).toContain("1 suspende em 3 dias");
    expect(h).toContain("nova tentativa amanhã");
    sem(renderizar(<ListaCobranca />, lista()), /suspende/);
  });

  it("sem faturas na aba, a frase de vazio do mês", () => {
    const h = renderizar(<ListaCobranca />, lista({ ...faturasFalsas, resultados: [], contagens: { todas: 0, atrasadas: 0, abertas: 0, pagas: 0 } }));
    expect(h).toContain("Nenhuma fatura em outubro.");
  });
});

describe("Fatura (CA-525-23, PLT-14)", () => {
  const h = renderizar(<DetalheDaFatura id={2} />, (c) => c.setQueryData(["plataforma", "fatura", 2], detalheDaFaturaPagaFalso));

  it("test_plt_14_fatura_paga_com_pagamento_historico_e_recibo", () => {
    for (const t of ["FAT-0002", "Pedalada Motos · Essencial · vence 17 set", "Plano Essencial · 17 set a 16 out", "R$ 130,00", "Paga", "Boleto", "Fatura criada", "Paga pelo boleto", "Processando", "Baixar recibo"]) expect(h).toContain(t);
    sem(h, /Desconto/, /Taxa do Asaas/, /Ver notas/, />Cobrar</);
  });

  it("a atrasada tem Cobrar, que abre o Cobrar dela, e não tem recibo", () => {
    const a = renderizar(<DetalheDaFatura id={3} />, (c) => c.setQueryData(["plataforma", "fatura", 3], detalheDaFaturaAtrasadaFalso));
    expect(a).toContain('href="/cobranca/3/cobrar"');
    sem(a, /Baixar recibo/);
  });
});

describe("Cobrar uma fatura (CA-525-24, PLT-19)", () => {
  const chave = ["plataforma", "fatura", 3, "cobrar"];
  const h = renderizar(<CobrarFatura id={3} />, (c) => c.setQueryData(chave, cobrancaDaFaturaFalsa));

  it("test_plt_19_cobrar_mostra_vencimento_canais_e_mensagem_so_para_ler", () => {
    for (const t of ["Cobrar fatura", "Roda Vida Locações · FAT-0003 · Profissional", "R$ 160,00", "Venceu em", "01 out · há 6 dias", "Suspensão automática", "16 out", "admin@rodavida.example", "Não vai: sem o aceite de mensagens pelo WhatsApp.", "A fatura FAT-0003 da empresa Roda Vida Locações, de R$ 160,00, venceu em 01 out", "Enviar cobrança"]) expect(h).toContain(t);
    sem(h, /type="checkbox"/, /Incluir link/, /sem multa/, /<textarea/, /Já enviado/);
  });

  it("o WhatsApp que vai mostra o destino; o que não vai, só o motivo, sem número", () => {
    const vai = { ...cobrancaDaFaturaFalsa, canais: [{ canal: "whatsapp" as const, destino: "(81) 99801-4477 · Marcelo", vai: true, motivo: null }] };
    expect(linhasDeCanais(vai)).toEqual([{ rotulo: "WhatsApp", valor: "(81) 99801-4477 · Marcelo" }]);
    expect(linhasDeCanais(cobrancaDaFaturaFalsa)[1]).toEqual({ rotulo: "WhatsApp", valor: "Não vai: sem o aceite de mensagens pelo WhatsApp." });
  });

  it("a fatura aberta mostra 'Vence em' e nenhuma suspensão", () => {
    const aberta = { ...cobrancaDaFaturaFalsa, dias_atraso: 0, vencimento: "2026-10-22", suspensao_automatica_em: null };
    const a = renderizar(<CobrarFatura id={3} />, (c) => c.setQueryData(chave, aberta));
    expect(a).toContain("Vence em");
    sem(a, /Venceu em/, /Suspensão automática/);
  });

  it("o 'Já enviado' lista o que a API mandou", () => {
    const a = renderizar(<CobrarFatura id={3} />, (c) => c.setQueryData(chave, { ...cobrancaDaFaturaFalsa, ja_enviado: [{ em: "2026-10-07T15:00:00Z", rotulo: "Cobrança enviada por Você · e-mail" }] }));
    expect(a).toContain("Já enviado");
    expect(a).toContain("Cobrança enviada por Você · e-mail");
  });

  it("o POST usa o código da fatura e uma vez só por chamada", async () => {
    const r = await plataformaFalso.cobrarFatura(3);
    expect(ultimaCobrancaFalsa()).toBe(3);
    expect(r.ja_enviado[0]?.rotulo).toContain("Cobrança enviada");
  });

  it("fatura que não se cobra: a mensagem da API", async () => {
    await expect(plataformaFalso.cobrancaDaFatura(2)).rejects.toMatchObject({ message: "Só a fatura aberta ou atrasada pode ser cobrada." });
  });
});

describe("Cobrar todas atrasadas (CA-525-25, PLT-19)", () => {
  it("test_plt_19_lote_com_uma_fatura", () => {
    const h = renderizar(<CobrarAtrasadas />, (c) => c.setQueryData(["plataforma", "lote-de-atrasadas"], loteFalso));
    for (const t of ["Cobrar 1 fatura atrasada", "Roda Vida Locações", "FAT-0003 · 6 dias atrasada", "R$ 160,00", "Total", "Enviar 1 cobrança", "Mensagem individual para cada empresa", "Cada empresa recebe a própria cobrança pelos canais da fatura: e-mail e, com o aceite, WhatsApp. O texto é fixo. A fatura aberta não entra."]) expect(h).toContain(t);
  });

  it("vários: título e botão no plural", () => {
    const dois = { faturas: [...loteFalso.faturas, { id: 9, codigo: "FAT-0009", empresa: { id: 20, nome_exibicao: "Vento Sul Veículos" }, dias_atraso: 1, valor_centavos: 13000 }], total_centavos: 29000 };
    const h = renderizar(<CobrarAtrasadas />, (c) => c.setQueryData(["plataforma", "lote-de-atrasadas"], dois));
    expect(h).toContain("Cobrar 2 faturas atrasadas");
    expect(h).toContain("Enviar 2 cobranças");
    expect(h).toContain("1 dia atrasada");
  });

  it("sem atrasada, o botão de enviar não aparece", () => {
    const h = renderizar(<CobrarAtrasadas />, (c) => c.setQueryData(["plataforma", "lote-de-atrasadas"], loteVazioFalso));
    expect(h).toContain("Nenhuma fatura atrasada.");
    sem(h, /Enviar \d* ?cobran/);
  });

  it("manda os códigos que a tela mostrou; a que ficou de fora vem com a frase", async () => {
    await plataformaFalso.cobrarAtrasadas([3]);
    expect(ultimaAcaoDeEmpresaFalsa()).toMatchObject({ acao: "cobrar-atrasadas", corpo: { faturas: [3] } });
    expect(frasesDasIgnoradas({ enviadas: 0, ignoradas: [{ id: 3, codigo: "FAT-0003", motivo: "paga" }, { id: 4, codigo: "FAT-0004", motivo: "cancelada" }, { id: 5, codigo: "FAT-0005", motivo: "enviada_agora" }, { id: 6, codigo: "FAT-0006", motivo: "nao_encontrada" }] })).toEqual(["FAT-0003 não foi cobrada: já está paga.", "FAT-0004 não foi cobrada: já está cancelada.", "FAT-0005 não foi cobrada de novo: a cobrança acabou de ser enviada.", "FAT-0006 não foi cobrada: fatura não encontrada."]);
  });
});

describe("Cancelamentos (CA-525-26 e 27, PLT-06, PLT-10)", () => {
  const com = (d = cancelamentosVaziosFalsos) => renderizar(<Cancelamentos />, (c) => c.setQueryData(["plataforma", "cancelamentos", null], d));

  it("test_plt_10_estado_vazio_do_seed", () => {
    const h = com();
    for (const t of ["Taxa de outubro", "0,00%", "0 de 2 pagantes", "Receita que sai", "R$ 0,00", "por mês", "Nenhuma empresa com cancelamento marcado.", "Últimos 12 meses · 0 cancelamentos", "Nenhum cancelamento nos últimos 12 meses.", "Outubro de 2026", "Setembro de 2026", "O motivo é escolhido por quem cancela"]) expect(h).toContain(t);
  });

  it("com os casos (a) e (b): taxa, Saindo, motivo e a Moto Rápida em teste", () => {
    const h = com(cancelamentosComCasosFalsos);
    for (const t of ["50,00%", "1 de 2 pagantes", "R$ 130,00", "Pedalada Motos", "Cancela em 17 out", "R$ 130,00 por mês", "Faltou alguma função", "Moto Rápida", "Em teste", "Preço alto para o meu tamanho", "100%", "Até 3 meses", 'href="/empresas/14"']) expect(h).toContain(t);
  });

  it("não tem o que a leva tirou", () => {
    sem(com(cancelamentosComCasosFalsos), /Ficaram após a oferta/, /Oferta/, /Média de 12 meses/, /Ligar/, /Exportar/, /Difícil de usar/);
  });

  it("a frase dos 3 primeiros meses usa o percentual da faixa que a API manda, também com 0,00%, e some sem cancelamento", () => {
    const comFaixa = (p: string | null) => ({ ...cancelamentosComCasosFalsos, quando_saem: { cancelamentos: 7, faixas: cancelamentosComCasosFalsos.quando_saem.faixas.map((f) => (f.faixa === "ate_3_meses" ? { ...f, percentual: p } : f)) } });
    expect(com(comFaixa("45.16"))).toContain("45,16% saem nos 3 primeiros meses.");
    expect(com(comFaixa("0.00"))).toContain("0,00% saem nos 3 primeiros meses.");
    sem(com(cancelamentosVaziosFalsos), /saem nos 3 primeiros meses/);
  });

  it("sem foto do mês, a taxa é um traço", () => {
    const h = com({ ...cancelamentosVaziosFalsos, taxa: { taxa_percentual: null, cancelamentos: 0, empresas_pagantes: null } });
    expect(h).toContain("—");
    sem(h, /pagantes</);
  });

  it("o seletor traz o mês de hoje e os 11 anteriores", () => {
    const m = mesesDoSeletor("2026-02");
    expect(m).toHaveLength(12);
    expect(m[0]?.valor).toBe("2026-02");
    expect(m[1]?.valor).toBe("2026-01");
    expect(m[2]?.valor).toBe("2025-12");
    expect(m[11]?.valor).toBe("2025-03");
  });
});
