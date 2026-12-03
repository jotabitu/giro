// T-483 · "Apagar dados do interessado" (VEN-28, AUD-06): o botão, a janela, o 409, a venda anonimizada e o vendedor que
// não marca como perdida sem assumir. Permissão e textos vêm da API; a tela só mostra.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { ErroApi, type Eu, type JanelaApagarDados, type VendaDetalhe } from "@/lib/api";
import { VENDA_DA_QUITACAO } from "@/testes/falsos/falso-vendas";

const sessao = vi.hoisted(() => ({ eu: null as unknown }));
vi.mock("@/lib/sessao", () => ({ useSessao: () => ({ eu: sessao.eu as Eu, sair: async () => {} }) }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push() {}, replace() {} }), usePathname: () => "/vendas/5", useSearchParams: () => new URLSearchParams("") }));

import { ApagarDadosDoInteressado, avisoDoConflito } from "./ApagarDados";
import { FormularioDaVenda } from "./TelaDaVenda";

sessao.eu = { filiais: [{ id: 1, nome: "Filial Centro" }], pode: { vendas_criar: true } };

const texto = (h: string) => h.replace(/<[^>]+>/g, "|").replace(/\|+/g, "|");
const html = (el: ReactElement) => renderToStaticMarkup(<QueryClientProvider client={new QueryClient()}>{el}</QueryClientProvider>);

const JANELA: JanelaApagarDados = {
  titulo: "Apagar dados do interessado",
  texto: "O nome e o celular de Carla Souza saem destas vendas, sem volta:",
  vendas: [
    { id: 5, codigo: "VEN-0005", veiculo: "Honda Biz 125" },
    { id: 6, codigo: "VEN-0006", veiculo: "Honda CG 160 Fan" },
  ],
  em_andamento: "A venda em andamento vai para perdida.",
  aviso: "Use só quando a pessoa pedir.",
};

const ACOES = { ...VENDA_DA_QUITACAO.acoes, registrar_transferencia: false };
const DO_SITE: VendaDetalhe = {
  ...(VENDA_DA_QUITACAO as VendaDetalhe),
  id: 5,
  codigo: "VEN-0005",
  status: "interessado",
  origem: "balcao",
  situacao_texto: "Interessado",
  cliente: null,
  interessado: { nome: "Carla Souza", celular: "85988881234" },
  comprador_nome: "Carla Souza",
  vendedor: null,
  locacao: null,
  motivo_perda: null,
  origem_site: { texto: "Contato pelo site em 07 out, 10:15" },
  nome_no_site: null,
  acoes: { ...ACOES, perder: true, assumir: { permitido: true, motivo: null }, apagar_dados_interessado: { permitido: true, motivo: null, janela: JANELA } },
  calculo: null,
  aprovacao: null,
  contrato: null,
  conta_entrada: null,
  documentos: null,
  perder_texto: "A venda sai das abertas e o veículo fica livre para outra proposta.",
  conclusao_texto: null,
};

describe("Venda · apagar dados do interessado (VEN-28, AUD-06)", () => {
  it("test_ven_28_botao_so_quando_a_api_permite", () => {
    expect(texto(html(<FormularioDaVenda venda={DO_SITE} />))).toContain("Apagar dados do interessado");
    const sem: VendaDetalhe = { ...DO_SITE, acoes: { ...DO_SITE.acoes, apagar_dados_interessado: { permitido: false, motivo: null, janela: null } } };
    expect(texto(html(<FormularioDaVenda venda={sem} />))).not.toContain("Apagar dados do interessado");
  });

  it("test_aud_06_janela_monta_so_do_que_a_api_manda", () => {
    const h = html(<ApagarDadosDoInteressado vendaId={5} janela={JANELA} aoFechar={() => {}} aoAvisar={() => {}} />);
    const t = texto(h);
    for (const esperado of [JANELA.titulo, JANELA.texto, "VEN-0005", "(Honda Biz 125)", "VEN-0006", "(Honda CG 160 Fan)", "A venda em andamento vai para perdida. Use só quando a pessoa pedir.", "Motivo", "Apagar dados", "Cancelar"]) expect(t).toContain(esperado);
    expect(h).toContain("<textarea");
    const semAndamento = texto(html(<ApagarDadosDoInteressado vendaId={5} janela={{ ...JANELA, em_andamento: null }} aoFechar={() => {}} aoAvisar={() => {}} />));
    expect(semAndamento).not.toContain("vai para perdida");
    expect(semAndamento).toContain("Use só quando a pessoa pedir.");
  });

  it("test_ven_28_409_vai_para_a_venda_e_o_403_do_suporte_fica_na_janela", () => {
    expect(avisoDoConflito(new ErroApi(409, "VEN-28", "Os dados deste interessado já foram apagados."))).toEqual({ tom: "critico", texto: "Os dados deste interessado já foram apagados." });
    expect(avisoDoConflito(new ErroApi(403, "PLT-07", "No modo suporte você não apaga dados do interessado."))).toBeNull();
  });

  it("test_ven_28_o_aviso_aparece_na_venda_recarregada", () => {
    const h = html(<FormularioDaVenda venda={DO_SITE} avisoDosDados={{ tom: "info", texto: "Dados do interessado apagados em 2 vendas." }} />);
    expect(texto(h)).toContain("Dados do interessado apagados em 2 vendas.");
  });

  it("test_aud_06_venda_anonimizada_sem_celular_sem_whatsapp_e_sem_o_botao", () => {
    const apagada: VendaDetalhe = {
      ...DO_SITE,
      status: "perdida",
      situacao_texto: "Perdida",
      interessado: { nome: "Interessado anonimizado", celular: "" },
      comprador_nome: "Interessado anonimizado",
      comprador_celular: "",
      motivo_perda: "Dados apagados a pedido do titular",
      acoes: { ...ACOES },
      perder_texto: null,
    };
    const h = html(<FormularioDaVenda venda={apagada} />);
    const t = texto(h);
    for (const esperado of ["Interessado anonimizado", "Site · Contato pelo site em 07 out, 10:15", "Sem vendedor", "Motivo da perda: Dados apagados a pedido do titular"]) expect(t).toContain(esperado);
    for (const ausente of ["Celular", "Chamar no WhatsApp", "Apagar dados do interessado", "O CPF é pedido"]) expect(t).not.toContain(ausente);
    expect(h).not.toContain("wa.me");
  });

  it("test_ven_28_vendedor_sem_assumir_nao_ve_marcar_como_perdida_nem_o_texto_dela", () => {
    const vendedor: VendaDetalhe = { ...DO_SITE, acoes: { ...ACOES, assumir: { permitido: true, motivo: null } } };
    const t = texto(html(<FormularioDaVenda venda={vendedor} />));
    expect(t).toContain("Assumir");
    expect(t).not.toContain("Marcar como perdida");
    expect(t).not.toContain("A venda sai das abertas");
  });
});
