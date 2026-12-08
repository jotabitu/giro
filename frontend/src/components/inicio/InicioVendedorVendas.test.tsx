// T-503 · Início do vendedor (VEN-08, VEN-09, VEN-12, VEN-16, FIN-09): meta, vendas, comissão, funil e propostas para retornar
// vêm de GET /api/vendas/resumo/; a tela só mostra. Referência: Vendedor-Desktop e Vendedor-Mobile.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import type { ResumoDeVendas } from "@/lib/api";

vi.mock("@/lib/ambiente", () => ({ useAgora: () => new Date("2026-10-07T13:00:00Z"), useAmbiente: () => ({ hoje: "2026-10-07" }) }));

import { RESUMO_DE_OUTUBRO } from "@/testes/falsos/falso-vendas";
import { NumerosDoVendedor } from "./NumerosDoVendedor";
import { PropostasDoVendedor } from "./PropostasDoVendedor";

const texto = (h: string) => h.replace(/<!-- -->/g, "").replace(/<[^>]+>/g, "|").replace(/\|+/g, "|");
function html(el: ReactElement, resumo?: ResumoDeVendas) {
  const c = new QueryClient();
  if (resumo) c.setQueryData(["vendas", "resumo", "2026-10"], resumo);
  return texto(renderToStaticMarkup(<QueryClientProvider client={c}>{el}</QueryClientProvider>));
}

const DA_BRUNA: ResumoDeVendas = {
  ...RESUMO_DE_OUTUBRO,
  funil: { interessados: 12, proposta: 6, negociacao: 3, vendido: 4 },
  conversao: { vendidas: 4, criadas: 12, pct: 33 },
  vendido: { quantidade: 4, soma_centavos: 3_120_000, comissao_centavos: 93_600, ticket_centavos: 780_000, vazio: null, mes_anterior: { quantidade: 4, soma_centavos: 5_500_000, ticket_centavos: 1_375_000 } },
  meta: { valor_centavos: 5_000_000, vendido_centavos: 3_120_000, pct: 62, faltam_dias: 24, texto: "62% de R$ 50.000,00 · faltam 24 dias" },
  comissao_prevista: { valor_centavos: 96_800, paga_em: "2026-11-05", texto: "paga em 05 nov" },
  propostas_para_retornar: [
    { venda_id: 170, codigo: "VEN-0170", comprador_nome: "Thiago Ramos", celular: "85999990001", veiculo: "Honda Biz 125 2024", valor_centavos: 1_320_000, status: "proposta", forma_texto: "Pix à vista", situacao_texto: "Proposta enviada", ultimo_contato_em: "2026-10-06T15:00:00Z" },
    { venda_id: 177, codigo: "VEN-0177", comprador_nome: "Diego Martins", celular: "85983332211", veiculo: "Honda CB 300F Twister", valor_centavos: 2_106_800, status: "aguardando_aprovacao", forma_texto: "entrada + 12×", situacao_texto: "Aguardando gerente", ultimo_contato_em: "2026-10-07T12:00:00Z" },
  ],
};

describe("Início do vendedor: números de vendas", () => {
  it("test_ven_09_meta_vendas_comissao_e_funil_da_api", () => {
    const t = html(<NumerosDoVendedor />, DA_BRUNA);
    for (const esperado of ["Meta de outubro", "R$ 31.200", "62% de R$ 50.000,00 · faltam 24 dias", "Vendas no mês", "|4|", "Comissão prevista", "R$ 968", "paga em 05 nov", "Meu funil", "conversão de 33% em 30 dias", "|12|Interessados|", "|6|Proposta|", "|3|Negociação|", "|4|Vendido|"]) expect(t, esperado).toContain(esperado);
  });

  it("test_ven_09_sem_meta_mostra_o_texto_da_api_e_sem_barra", () => {
    const sem = { ...DA_BRUNA, meta: { ...DA_BRUNA.meta, valor_centavos: null, pct: null, faltam_dias: null, texto: "Sem meta em outubro." } };
    const h = renderToStaticMarkup(<QueryClientProvider client={(() => { const c = new QueryClient(); c.setQueryData(["vendas", "resumo", "2026-10"], sem); return c; })()}><NumerosDoVendedor /></QueryClientProvider>);
    expect(texto(h)).toContain("Sem meta em outubro.");
    expect(h).not.toContain('role="progressbar"');
  });

  it("test_plt_12_sem_o_modulo_de_vendas_nada_aparece", () => {
    expect(html(<NumerosDoVendedor />)).toBe("");
    expect(html(<PropostasDoVendedor />)).toBe("");
  });
});

describe("Início do vendedor: propostas para retornar", () => {
  it("test_ven_16_lista_na_ordem_da_api_com_ultimo_contato_e_whatsapp", () => {
    const h = renderToStaticMarkup(<QueryClientProvider client={(() => { const c = new QueryClient(); c.setQueryData(["vendas", "resumo", "2026-10"], DA_BRUNA); return c; })()}><PropostasDoVendedor /></QueryClientProvider>);
    const t = texto(h);
    expect(t).toContain("Propostas para retornar · 2");
    expect(t).toContain("da mais antiga para a mais recente");
    expect(t.indexOf("Thiago Ramos")).toBeLessThan(t.indexOf("Diego Martins"));
    for (const esperado of ["Pix à vista", "entrada + 12×", "Honda Biz 125 2024", "R$ 13.200", "ontem", "Aguardando gerente", "Honda CB 300F Twister", "R$ 21.068", "há 1 h"]) expect(t, esperado).toContain(esperado);
    expect(h.match(/Chamar no WhatsApp/g)).toHaveLength(2);
    expect(h).toContain("https://wa.me/5585983332211");
  });

  it("test_ven_19_sem_propostas_abertas_usa_o_texto_da_api", () => {
    const vazio = { ...DA_BRUNA, propostas_para_retornar: [], propostas_vazio: "Você não tem propostas abertas." };
    expect(html(<PropostasDoVendedor />, vazio)).toContain("Você não tem propostas abertas.");
  });
});
