// T-483 · "Trocar vendedor" (VEN-28): o botão com e sem `permitido`, a janela com a pessoa atual desligada, a mensagem do 200, o 409 e o 403.
// Permissão, textos e pessoas vêm da API; a tela só mostra.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ErroApi, type Eu, type JanelaTrocarVendedor, type VendaDetalhe } from "@/lib/api";
import { http } from "@/lib/api/http";
import { vendasApi } from "@/lib/api/vendas";
import { VENDA_DA_QUITACAO } from "@/testes/falsos/falso-vendas";

const sessao = vi.hoisted(() => ({ eu: null as unknown }));
vi.mock("@/lib/sessao", () => ({ useSessao: () => ({ eu: sessao.eu as Eu, sair: async () => {} }) }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push() {}, replace() {} }), usePathname: () => "/vendas/5", useSearchParams: () => new URLSearchParams("") }));

import { TrocarVendedor, avisoDoConflitoDaTroca } from "./TrocarVendedor";
import { FormularioDaVenda } from "./TelaDaVenda";

sessao.eu = { filiais: [{ id: 1, nome: "Filial Centro" }], pode: { vendas_criar: true } };

const texto = (h: string) => h.replace(/<[^>]+>/g, "|").replace(/\|+/g, "|");
const html = (el: ReactElement) => renderToStaticMarkup(<QueryClientProvider client={new QueryClient()}>{el}</QueryClientProvider>);

const JANELA: JanelaTrocarVendedor = {
  titulo: "Trocar vendedor",
  texto: "Quem você escolher passa a ser o vendedor desta venda e recebe a comissão dela.",
  pessoas: [
    { id: 3, nome: "Bruna Alves", texto: "Bruna Alves passa a ser o vendedor desta venda e recebe a comissão dela.", atual: true },
    { id: 1, nome: "Mariana Costa", texto: "Mariana Costa passa a ser o vendedor desta venda e recebe a comissão dela.", atual: false },
  ],
  botao: "Trocar vendedor",
};

const BALCAO: VendaDetalhe = {
  ...(VENDA_DA_QUITACAO as VendaDetalhe),
  id: 5,
  codigo: "VEN-0005",
  status: "proposta",
  origem: "balcao",
  situacao_texto: "Proposta enviada",
  vendedor: { id: 3, nome: "Bruna Alves" },
  origem_site: null,
  acoes: { ...VENDA_DA_QUITACAO.acoes, registrar_transferencia: false, trocar_vendedor: { permitido: true, motivo: null, janela: JANELA } },
};

afterEach(() => vi.restoreAllMocks());

describe("Venda · trocar vendedor (VEN-28)", () => {
  it("test_ven_28_botao_trocar_vendedor_so_quando_a_api_permite", () => {
    const t = texto(html(<FormularioDaVenda venda={BALCAO} />));
    expect(t).toContain("Trocar vendedor");
    expect(t).toContain("Bruna Alves");
    const sem: VendaDetalhe = { ...BALCAO, acoes: { ...BALCAO.acoes, trocar_vendedor: { permitido: false, motivo: null, janela: null } } };
    expect(texto(html(<FormularioDaVenda venda={sem} />))).not.toContain("Trocar vendedor");
  });

  it("test_ven_28_janela_abre_na_pessoa_atual_com_o_botao_desligado", () => {
    const h = html(<TrocarVendedor vendaId={5} janela={JANELA} aoFechar={() => {}} aoAvisar={() => {}} />);
    const t = texto(h);
    for (const esperado of [JANELA.titulo, JANELA.texto, "Bruna Alves", "Mariana Costa", "Cancelar"]) expect(t).toContain(esperado);
    expect(t).not.toContain(JANELA.pessoas[1]!.texto);
    expect(h).toMatch(/<button[^>]*disabled[^>]*>Trocar vendedor<\/button>/);
    expect(h).toMatch(/<option value="3" selected/);
  });

  it("test_ven_28_a_pessoa_atual_e_a_unica_escolha_deixa_o_botao_desligado", () => {
    const so = { ...JANELA, pessoas: [JANELA.pessoas[0]!] };
    expect(html(<TrocarVendedor vendaId={5} janela={so} aoFechar={() => {}} aoAvisar={() => {}} />)).toMatch(/<button[^>]*disabled[^>]*>Trocar vendedor<\/button>/);
  });

  it("test_ven_28_pedido_manda_o_vendedor_e_o_200_traz_a_mensagem", async () => {
    const patch = vi.spyOn(http, "patch").mockResolvedValue({ mensagem: "Vendedor trocado para Mariana Costa.", venda: BALCAO });
    const r = await vendasApi.trocarVendedor(5, 1);
    expect(patch).toHaveBeenCalledWith("/api/vendas/5/vendedor/", { vendedor_id: 1 });
    expect(r.mensagem).toBe("Vendedor trocado para Mariana Costa.");
    const h = html(<FormularioDaVenda venda={BALCAO} avisoDosDados={{ tom: "info", texto: r.mensagem }} />);
    expect(texto(h)).toContain("Vendedor trocado para Mariana Costa.");
  });

  it("test_ven_28_409_vai_para_a_venda_e_o_403_do_suporte_fica_na_janela", () => {
    expect(avisoDoConflitoDaTroca(new ErroApi(409, "VEN-28", "Esta venda ainda não tem vendedor. Toque em Assumir."))).toEqual({ tom: "critico", texto: "Esta venda ainda não tem vendedor. Toque em Assumir." });
    expect(avisoDoConflitoDaTroca(new ErroApi(403, "PLT-07", "No modo suporte você não troca o vendedor."))).toBeNull();
  });
});

describe("Venda · envio da proposta (VEN-15, VEN-19)", () => {
  const ENVIADA: VendaDetalhe = { ...BALCAO, acoes: { ...BALCAO.acoes, enviar: true, editar: true, registrar_resposta: true } };

  it("test_ven_15_copiar_link_so_na_proposta_enviada_e_aberta", () => {
    expect(texto(html(<FormularioDaVenda venda={ENVIADA} />))).toContain("Copiar link");
    const negociacao: VendaDetalhe = { ...ENVIADA, status: "negociacao" };
    expect(texto(html(<FormularioDaVenda venda={negociacao} />))).toContain("Copiar link");
    const interessado: VendaDetalhe = { ...ENVIADA, status: "interessado" };
    expect(texto(html(<FormularioDaVenda venda={interessado} />))).not.toContain("Copiar link");
    const sem: VendaDetalhe = { ...ENVIADA, acoes: { ...ENVIADA.acoes, enviar: false } };
    expect(texto(html(<FormularioDaVenda venda={sem} />))).not.toContain("Copiar link");
  });

  it("test_ven_15_copiar_link_pede_um_link_novo_sem_corpo", async () => {
    const post = vi.spyOn(http, "post").mockResolvedValue({ link: "https://motorapida.giro.ceo/proposta#abc", expira_em: "2026-10-14T13:00:00Z", aviso: "O link anterior deixa de valer." });
    const r = await vendasApi.copiarLinkDaProposta(5);
    expect(post).toHaveBeenCalledWith("/api/vendas/5/proposta/link/", {});
    expect(r.aviso).toBe("O link anterior deixa de valer.");
  });

  it("test_ven_19_enviar_devolve_o_texto_pronto_da_api", async () => {
    const texto = "A proposta foi salva, mas este cliente não tem e-mail cadastrado. Copie o link e envie para ele.";
    vi.spyOn(http, "post").mockResolvedValue({ email_enviado: false, texto, venda: ENVIADA });
    const r = await vendasApi.enviar(5);
    expect(r.email_enviado).toBe(false);
    expect(r.texto).toBe(texto);
  });
});
