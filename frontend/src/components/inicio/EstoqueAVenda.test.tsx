// T-487 · Bloco do ticket médio no início (VEN-12; o estoque à venda saiu na T-543) com os números de docs/regras/dados-de-teste.md
// (Filial Centro em 07 out). Tudo vem da API; a tela só mostra.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import type { Eu, InicioDe, TicketMedio } from "@/lib/api";
import { BlocoTicketMedio } from "./EstoqueAVenda";

const sessao = vi.hoisted(() => ({ eu: null as unknown }));
vi.mock("@/lib/sessao", () => ({ useSessao: () => ({ eu: sessao.eu as Eu, sair: async () => {} }) }));

import { InicioGerente } from "./InicioGerente";

const html = (el: ReactElement) => renderToStaticMarkup(<QueryClientProvider client={new QueryClient()}>{el}</QueryClientProvider>);
const texto = (h: string) => h.replace(/<[^>]+>/g, "|").replace(/\|+/g, "|");

const SEM_VENDAS: TicketMedio = {
  mes: "novembro",
  vendas: 0,
  soma_centavos: 0,
  ticket_centavos: null,
  subtitulo: "Vendas de novembro · Filial Centro",
  rotulo: "Ticket médio de novembro",
  resumo: null,
  vazio: "Sem vendas em novembro.",
  mes_anterior: { mes: "outubro", vendas: 0, soma_centavos: 0, ticket_centavos: null },
  variacao_pct: null,
  comparacao: null,
};

describe("Ticket médio do mês (VEN-12)", () => {
  it("test_ven_12_sem_vendas_ate_o_fluxo_de_venda", () => {
    const t = texto(html(<BlocoTicketMedio t={SEM_VENDAS} />));
    expect(t).toContain("Vendas de novembro · Filial Centro");
    expect(t).toContain("Sem vendas em novembro.");
    expect(t).not.toContain("R$");
  });

  it("test_ven_12_ticket_e_comparacao_como_a_api_manda", () => {
    const outubro = {
      ...SEM_VENDAS,
      mes: "outubro",
      vendas: 4,
      soma_centavos: 3120000,
      ticket_centavos: 780000,
      subtitulo: "Vendas de outubro · Filial Centro",
      rotulo: "Ticket médio de outubro",
      resumo: "4 vendas · R$ 31.200,00",
      vazio: null,
      comparacao: "−43,27% em relação a setembro (R$ 13.750,00)",
      variacao_pct: "-43.27",
    };
    const t = texto(html(<BlocoTicketMedio t={outubro} />));
    expect(t).toContain("Ticket médio de outubro");
    expect(t).toContain("R$ 7.800,00");
    expect(t).toContain("4 vendas · R$ 31.200,00");
    expect(t).toContain("−43,27% em relação a setembro (R$ 13.750,00)");
  });
});

describe("início do gerente com os blocos", () => {
  sessao.eu = { filiais: [{ id: 1, nome: "Filial Centro" }], pode: { locacoes_criar: true } };
  const base = { variante: "gerente", saudacao: "Bom dia, Rodrigo", atualizado_em: "2026-10-07T12:00:00Z", aprovacoes: { total: 0, mais_antigo: null, itens: [] }, kpis: [], equipe_hoje: [], frota_filial: { total: 0, segmentos: [] } };

  it("test_ven_12_ticket_aparece_quando_a_api_manda", () => {
    const d = { ...base, ticket_medio: SEM_VENDAS } as unknown as InicioDe<"gerente">;
    const t = texto(html(<InicioGerente d={d} />));
    expect(t).not.toContain("Estoque à venda");
    expect(t).not.toContain("Parados à venda");
    expect(t).toContain("Ticket médio do mês");
  });

  it("test_ven_12_sem_o_bloco_nada_aparece", () => {
    const t = texto(html(<InicioGerente d={base as unknown as InicioDe<"gerente">} />));
    expect(t).not.toContain("Estoque à venda");
    expect(t).not.toContain("Parados à venda");
    expect(t).not.toContain("Ticket médio");
  });
});
