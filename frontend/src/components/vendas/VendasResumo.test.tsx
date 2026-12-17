// T-503 1c · Os números do topo, o funil, o total das vendidas e as metas (VEN-08, VEN-09, VEN-12, VEN-19), com o caso de
// outubro de docs/regras/dados-de-teste.md. Tudo vem de GET /api/vendas/resumo/ e /metas/; a tela só mostra.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import type { Eu, ResumoDeVendas } from "@/lib/api";

const sessao = vi.hoisted(() => ({ eu: null as unknown }));
vi.mock("@/lib/sessao", () => ({ useSessao: () => ({ eu: sessao.eu as Eu, sair: async () => {} }) }));
vi.mock("@/lib/ambiente", () => ({ useAgora: () => new Date("2026-10-07T13:00:00Z"), useAmbiente: () => ({ hoje: "2026-10-07" }) }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push() {}, replace() {} }), usePathname: () => "/vendas", useSearchParams: () => new URLSearchParams("") }));

import { METAS_DE_OUTUBRO, RESUMO_DE_OUTUBRO, VENDA_DA_QUITACAO } from "@/testes/falsos/falso-vendas";
import { ListaDeVendas } from "./ListaDeVendas";
import { CamposDasMetas } from "./MetasDeVendas";

const texto = (h: string) => h.replace(/<!-- -->/g, "").replace(/<[^>]+>/g, "|").replace(/\|+/g, "|");
function html(el: ReactElement, semear?: (c: QueryClient) => void) {
  const c = new QueryClient();
  semear?.(c);
  return renderToStaticMarkup(<QueryClientProvider client={c}>{el}</QueryClientProvider>);
}
function tela(perfil: string, resumo: ResumoDeVendas = RESUMO_DE_OUTUBRO) {
  sessao.eu = { perfil, filiais: [{ id: 1, nome: "Filial Centro" }], pode: { vendas_criar: true } };
  return html(<ListaDeVendas />, (c) => c.setQueryData(["vendas", "resumo", "2026-10"], resumo));
}
const SEM_META: ResumoDeVendas = { ...RESUMO_DE_OUTUBRO, meta: { ...RESUMO_DE_OUTUBRO.meta, valor_centavos: null, pct: null, texto: "Sem meta em outubro." } };
const botoesDeMeta = (h: string) => h.split(">Definir metas<").length - 1;

describe("Vendas: números do mês", () => {
  it("test_ven_12_mostra_os_quatro_numeros_de_outubro", () => {
    const t = texto(tela("gerente"));
    for (const esperado of ["Vendido em outubro", "R$ 47.100", "5 vendas · 94% da meta de R$ 50.000", "Em negociação", "R$ 56.068", "3 propostas abertas", "Aguardando aprovação", "desconto acima de 5%"]) expect(t).toContain(esperado);
    expect(t).not.toContain("Veículos à venda"); // CA-543-21: o cartão saiu (T-543)
  });

  it("test_ven_08_mostra_o_funil_e_a_conversao_da_api", () => {
    const t = texto(tela("gerente"));
    expect(t).toContain("Funil de outubro");
    expect(t).toContain("conversão de 38% em 30 dias");
    for (const etapa of ["|13|Interessados|", "|6|Proposta|", "|3|Negociação|", "|5|Vendido|"]) expect(t).toContain(etapa);
  });

  it("test_ven_12_mostra_o_total_no_titulo_das_vendidas", () => {
    expect(texto(tela("gerente"))).toContain("Vendidas em outubro|R$ 47.100,00 · comissão R$ 936,00|");
  });

  it("test_ven_12_sem_comissao_no_mes_o_titulo_traz_so_o_total", () => {
    const sem = { ...RESUMO_DE_OUTUBRO, vendido: { ...RESUMO_DE_OUTUBRO.vendido, comissao_centavos: 0 } };
    expect(texto(tela("gerente", sem))).toContain("Vendidas em outubro|R$ 47.100,00|");
  });

  it("test_ven_19_busca_no_cabecalho_do_desktop", () => {
    const h = tela("vendedor");
    expect(h).toContain('placeholder="Cliente, veículo ou número"');
    expect(h).toContain('type="search"');
  });

  it("test_ven_09_quem_define_a_meta_ve_o_botao", () => {
    // Cabeçalho (desktop) e cartão do vendido (celular).
    expect(botoesDeMeta(tela("gerente"))).toBe(2);
    expect(botoesDeMeta(tela("administrador"))).toBe(2);
    expect(botoesDeMeta(tela("vendedor"))).toBe(0);
    expect(botoesDeMeta(tela("financeiro"))).toBe(0);
  });

  it("test_ven_09_sem_meta_mostra_o_texto_da_api", () => {
    const gerente = tela("gerente", SEM_META);
    expect(texto(gerente)).toContain("5 vendas · Sem meta em outubro.");
    expect(botoesDeMeta(gerente)).toBe(3); // mais o do cartão no desktop
    const vendedor = tela("vendedor", SEM_META);
    expect(texto(vendedor)).toContain("5 vendas · Sem meta em outubro.");
    expect(botoesDeMeta(vendedor)).toBe(0);
  });

  it("test_ven_12_mes_sem_venda_usa_o_texto_da_api", () => {
    const vazio = { ...SEM_META, vendido: { ...SEM_META.vendido, quantidade: 0, soma_centavos: 0, vazio: "Sem vendas em outubro." } };
    const t = texto(tela("gerente", vazio));
    expect(t).toContain("Sem vendas em outubro · Sem meta em outubro.");
    expect(t).not.toContain("Vendidas em outubro|R$");
  });

  it("no desktop, as transferências vêm antes das propostas também no DOM (Tab e leitor de tela)", () => {
    sessao.eu = { perfil: "gerente", filiais: [{ id: 1, nome: "Filial Centro" }], pode: { vendas_criar: true } };
    const h = html(<ListaDeVendas />, (c) => c.setQueryData(["vendas", "pendentes", ""], { proximo: null, anterior: null, resultados: [VENDA_DA_QUITACAO] }));
    const transferencias = h.indexOf('aria-label="Transferências pendentes"');
    expect(transferencias).toBeGreaterThan(-1);
    expect(transferencias).toBeLessThan(h.indexOf('aria-label="Propostas"'));
    expect(h).not.toContain("md:order-first");
  });

  it("test_ven_09_campos_das_metas_com_a_soma_da_api", () => {
    const h = html(<CamposDasMetas quadro={METAS_DE_OUTUBRO} aoSalvar={() => {}} />);
    expect(h).toContain('value="R$ 50.000,00"');
    expect(h).toContain('placeholder="Sem meta"');
    const t = texto(h);
    for (const esperado of ["Bruna Alves", "Felipe Nunes", "Meta da filial|R$ 50.000,00", METAS_DE_OUTUBRO.ajuda]) expect(t).toContain(esperado);
  });
});
