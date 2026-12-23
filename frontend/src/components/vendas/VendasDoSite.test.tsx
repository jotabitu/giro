// T-483 · Vendas e Venda com a venda que veio do site (VEN-28): origem "Site", "Nome no site" e o botão "Assumir".
// O texto da origem, o nome digitado e a permissão de assumir vêm da API; a tela só mostra.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import type { Eu, ListaDeVendas, Venda, VendaDetalhe } from "@/lib/api";

const sessao = vi.hoisted(() => ({ eu: null as unknown }));
vi.mock("@/lib/sessao", () => ({ useSessao: () => ({ eu: sessao.eu as Eu, sair: async () => {} }) }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push() {}, replace() {} }), usePathname: () => "/vendas", useSearchParams: () => new URLSearchParams("") }));

import { FormularioDaVenda } from "./TelaDaVenda";
import { ListaDeVendas as TelaVendas } from "./ListaDeVendas";

sessao.eu = { filiais: [{ id: 1, nome: "Filial Centro" }], pode: { vendas_criar: true } };

const texto = (h: string) => h.replace(/<[^>]+>/g, "|").replace(/\|+/g, "|");
function html(el: ReactElement, semear?: (c: QueryClient) => void) {
  const c = new QueryClient();
  semear?.(c);
  return renderToStaticMarkup(<QueryClientProvider client={c}>{el}</QueryClientProvider>);
}

const NENHUMA = { editar: false, enviar: false, registrar_resposta: false, pedir_aprovacao: false, perder: false, cancelar: false, registrar_transferencia: false, preparar_assinatura: false, cancelar_assinatura: false, copiar_link_contrato: false, reenviar_contrato: false, gerar_locacao: false, mudar_modalidade: false, assumir: { permitido: false, motivo: null }, apagar_dados_interessado: { permitido: false, motivo: null, janela: null }, trocar_vendedor: { permitido: false, motivo: null, janela: null } };

const DO_SITE: Venda = {
  id: 181,
  codigo: "VEN-0181",
  status: "interessado",
  origem: "balcao",
  origem_rotulo: "Balcão",
  tipo_contrato: "venda",
  tipo_contrato_rotulo: "Venda",
  preco_tabela_travado: true,
  preco_tabela_digitado_por: null,
  modalidade: "venda",
  condicoes_compra: null,
  parcelamento: null,
  motivo_cancelamento: null,
  descricao: "",
  cliente: null,
  interessado: { nome: "Carla Souza", celular: "85988881234" },
  comprador_nome: "Carla Souza",
  comprador_celular: "85988881234",
  veiculo: { id: 701, placa: "PVE1A07", modelo: "Honda Biz 125 2023" },
  filial: { id: 1, nome: "Filial Centro" },
  vendedor: null,
  locacao: null,
  valor: 0,
  preco_final_centavos: 0,
  forma: "",
  forma_texto: "",
  situacao_texto: "Interessado",
  motivo_perda: null,
  proposta_enviada_em: null,
  proposta_vence_em: null,
  ultimo_contato_em: null,
  perdida_em: null,
  vendida_em: null,
  comissao_centavos: null,
  transferencia: { feita_em: null, registrada_por: null, pendente: false },
  contrato_pdf_disponivel: false,
  origem_site: { texto: "Contato pelo site em 07 out, 10:15" },
  nome_no_site: null,
  acoes: { ...NENHUMA, editar: true, assumir: { permitido: true, motivo: null } },
};

const lista = (resultados: Venda[]): ListaDeVendas => ({ proximo: null, anterior: null, resultados });

describe("Vendas (lista) · venda do site", () => {
  const hoje = new Date().toISOString().slice(0, 10);
  const lucas: Venda = { ...DO_SITE, id: 182, codigo: "VEN-0182", cliente: { id: 1206, nome: "Lucas Ferreira" }, interessado: null, comprador_nome: "Lucas Ferreira", nome_no_site: "Lucas F.", origem_site: { texto: "Contato pelo site em 07 out, 11:30" } };
  const assumida: Venda = { ...DO_SITE, id: 183, codigo: "VEN-0183", vendedor: { id: 3, nome: "Bruna Alves" }, acoes: { ...NENHUMA, editar: true } };
  const semear = (c: QueryClient) => {
    c.setQueryData(["vendas", "pendentes", ""], lista([]));
    c.setQueryData(["vendas", "abertas", "todas", "", null], lista([DO_SITE, lucas, assumida]));
    c.setQueryData(["vendas", "vendidas", hoje.slice(0, 7), "", null], lista([]));
  };

  it("test_ven_28_lista_mostra_origem_site_nome_no_site_e_sem_vendedor", () => {
    const t = texto(html(<TelaVendas />, semear));
    for (const esperado of ["Carla Souza", "VEN-0181 · sem vendedor", "Site · Contato pelo site em 07 out, 10:15", "Nome no site: Lucas F.", "Site · Contato pelo site em 07 out, 11:30", "VEN-0183 · Bruna"]) expect(t).toContain(esperado);
    // O "Nome no site" só aparece quando a API manda.
    expect(t.match(/Nome no site/g)).toHaveLength(2);
  });

  it("test_ven_28_assumir_so_onde_a_api_permite", () => {
    const h = html(<TelaVendas />, semear);
    expect(h).toContain('aria-label="Assumir VEN-0181"');
    expect(h).toContain('aria-label="Assumir VEN-0182"');
    expect(h).not.toContain('aria-label="Assumir VEN-0183"');
  });
});

describe("Venda · do site", () => {
  it("test_ven_28_venda_sem_vendedor_mostra_origem_e_o_botao_assumir", () => {
    const detalhe = { ...DO_SITE, documentos: null, perder_texto: null, conclusao_texto: null, calculo: null } as unknown as VendaDetalhe;
    const t = texto(html(<FormularioDaVenda venda={detalhe} />));
    for (const esperado of ["Origem", "Site · Contato pelo site em 07 out, 10:15", "Vendedor", "Sem vendedor", "Assumir"]) expect(t).toContain(esperado);
    expect(t).not.toContain("Nome no site");
  });

  it("test_ven_28_venda_assumida_nao_tem_o_botao_assumir_e_mostra_o_vendedor", () => {
    const detalhe = { ...DO_SITE, vendedor: { id: 3, nome: "Bruna Alves" }, nome_no_site: "Carla S.", acoes: { ...NENHUMA, editar: true }, documentos: null, perder_texto: null, conclusao_texto: null, calculo: null } as unknown as VendaDetalhe;
    const t = texto(html(<FormularioDaVenda venda={detalhe} />));
    expect(t).toContain("Bruna Alves");
    expect(t).toContain("Nome no site");
    expect(t).not.toContain("|Assumir|");
  });
});
