// Vendas na API real (docs/api/vendas.md). Só abre com o recurso `vendas_comissoes` (PLT-12); o vistoriador recebe 403.
// Fase 1a da T-502: lista, detalhe, simular, criar, editar, enviar (só o estado e a data), resposta, pedir aprovação e perder.
// Fase 1b: assinatura (contrato e entrada), link e reenvio do contrato, PDF e transferência no Detran.
import { chamarArquivo, http } from "./http";
import type { LinkDoContrato } from "./tipos-locacoes";
import type { CartaoDoMostruario, DadosApagados, VendedorTrocado, ConfiguracaoDaVitrine, EdicaoDaVenda, EdicaoDaVitrine, FaixaDaVitrine, Mostruario, SelecaoDaVitrine, FiltroDeVendas, ListaDeVendas, DefinirMetas, ModalidadesDaVenda, QuadroDeMetas, ResumoDeVendas, LinkDaProposta, LocacaoGerada, NovaVenda, PropostaDaVenda, SimulacaoDaVenda, VendaCriada, VendaDetalhe, VendaEnviada } from "./tipos-vendas";

export const vendasApi = {
  listar(f: FiltroDeVendas = {}): Promise<ListaDeVendas> {
    return http.get("/api/vendas/", {
      origem: f.origem,
      transferencia_pendente: f.transferencia_pendente ? "true" : undefined,
      aba: f.aba,
      status: f.status,
      mes: f.mes,
      veiculo: f.veiculo === undefined ? undefined : String(f.veiculo),
      busca: f.busca || undefined,
      cursor: f.cursor,
    });
  },

  /** Números do topo, funil, conversão, vendido e meta do mês (AAAA-MM), nas filiais do `X-Filial`. */
  resumo(mes: string): Promise<ResumoDeVendas> {
    return http.get("/api/vendas/resumo/", { mes });
  },

  /** VEN-09: gerente e administrador. Sem `filial`, vale a única do `X-Filial`; com "Todas as filiais", a API responde 400. */
  metas(mes: string, filial?: number): Promise<QuadroDeMetas> {
    return http.get("/api/vendas/metas/", { mes, filial: filial === undefined ? undefined : String(filial) });
  },

  /** `valor_centavos: null` deixa o vendedor sem meta. */
  definirMetas(corpo: DefinirMetas): Promise<QuadroDeMetas> {
    return http.put("/api/vendas/metas/", corpo);
  },

  /** VEN-29: a seção "Modalidade" da Nova venda; `mostrar: false` com a LOC-18 desligada. */
  modalidades(): Promise<ModalidadesDaVenda> {
    return http.get("/api/vendas/modalidades/");
  },

  obter(id: number): Promise<VendaDetalhe> {
    return http.get(`/api/vendas/${id}/`);
  },

  /** A tela chama a cada mudança; não grava (ADR 0005). Preço final, saldo, parcelas, comissão e `precisa_aprovacao` vêm daqui. */
  simular(corpo: PropostaDaVenda & ({ veiculo_id: number } | { venda_id: number })): Promise<SimulacaoDaVenda> {
    return http.post("/api/vendas/simular/", corpo);
  },

  /** Com `acao=enviar`, a resposta traz também `texto` e `email_enviado` do envio (VEN-19); nas outras ações, nulos. */
  criar(corpo: NovaVenda): Promise<VendaCriada> {
    return http.post("/api/vendas/", corpo);
  },

  editar(id: number, corpo: EdicaoDaVenda): Promise<VendaDetalhe> {
    return http.patch(`/api/vendas/${id}/`, corpo);
  },

  /** Interessado → proposta, ou reenvio. `texto` (VEN-19) vem pronto, com ou sem e-mail no cadastro. */
  enviar(id: number, confirmarJuros = false): Promise<VendaEnviada> {
    return http.post(`/api/vendas/${id}/enviar/`, confirmarJuros ? { confirmar_juros: true } : {});
  },

  /** "Gerar locação" (VEN-29, T-543): cria a locação `aguardando_retirada` das condições da proposta. Juros acima de 1% pedem `confirmar_juros`. */
  gerarLocacao(id: number, confirmarJuros = false): Promise<LocacaoGerada> {
    return http.post(`/api/vendas/${id}/locacao/`, confirmarJuros ? { confirmar_juros: true } : {});
  },

  /** "Copiar link" da proposta (VEN-15, S-15): token novo a cada chamada; o link só existe nesta resposta. */
  copiarLinkDaProposta(id: number): Promise<LinkDaProposta> {
    return http.post(`/api/vendas/${id}/proposta/link/`, {});
  },

  /** Proposta → negociação. A nota vai só para a auditoria. */
  registrarResposta(id: number, nota: string): Promise<VendaDetalhe> {
    return http.post(`/api/vendas/${id}/resposta/`, nota ? { nota } : {});
  },

  /** `desconto` é o último campo digitado: o percentual ou o preço final (VEN-02, T-545). */
  pedirAprovacao(id: number, desconto: { desconto_pct: string } | { preco_final_centavos: number | null }, motivo?: string, confirmarJuros = false): Promise<VendaDetalhe> {
    return http.post(`/api/vendas/${id}/pedir-aprovacao/`, { ...desconto, ...(motivo ? { motivo } : {}), ...(confirmarJuros ? { confirmar_juros: true } : {}) });
  },

  /** O motivo é obrigatório (VEN-13). */
  perder(id: number, motivo: string): Promise<VendaDetalhe> {
    return http.post(`/api/vendas/${id}/perder/`, { motivo });
  },

  /** VEN-28, AUD-06: só o administrador. 409 `VEN-28` quando os dados já foram apagados; 403 `PLT-07` no suporte. */
  apagarDadosDoInteressado(id: number, motivo: string): Promise<DadosApagados> {
    return http.post(`/api/vendas/${id}/apagar-dados-interessado/`, { motivo });
  },

  /** VEN-28: quem assume a venda do site sem vendedor vira o vendedor. 409 `VEN-28` quando outra pessoa assumiu antes. */
  assumir(id: number): Promise<VendaDetalhe> {
    return http.post(`/api/vendas/${id}/assumir/`, {});
  },

  /** VEN-28: gerente e administrador. 200 `{mensagem, venda}`; 400 no campo `vendedor_id`; 409 (sem vendedor ou fora de andamento); 403 `PLT-07` no suporte. */
  trocarVendedor(id: number, vendedorId: number): Promise<VendedorTrocado> {
    return http.patch(`/api/vendas/${id}/vendedor/`, { vendedor_id: vendedorId });
  },

  /** "Preparar assinatura" (VEN-15): o contrato de compra e venda e a conta da entrada, na mesma transação. Juros acima de 1% pedem `confirmar_juros` (VEN-04, VEN-30). */
  prepararAssinatura(id: number, confirmarJuros = false): Promise<VendaDetalhe> {
    return http.post(`/api/vendas/${id}/assinatura/`, confirmarJuros ? { confirmar_juros: true } : {});
  },

  /** "Cancelar assinatura" (VEN-19): contrato e cobrança da entrada cancelados; a proposta volta a se editar. */
  cancelarAssinatura(id: number): Promise<VendaDetalhe> {
    return http.delete(`/api/vendas/${id}/assinatura/`);
  },

  /** Token novo a cada chamada (T-411, S-15); o anterior deixa de valer. */
  copiarLinkDoContrato(id: number): Promise<LinkDoContrato> {
    return http.post(`/api/vendas/${id}/contrato/link/`, {});
  },

  async reenviarContrato(id: number): Promise<void> {
    await http.post(`/api/vendas/${id}/contrato/reenviar/`, {});
  },

  /** URL de 15 minutos do PDF (o assinado, se houver). */
  pdfDoContrato(id: number): Promise<{ url: string; url_expira_em: string }> {
    return http.get(`/api/vendas/${id}/contrato/pdf/`);
  },

  /** VEN-17: administrador e gerente da filial, na venda `vendida`. */
  registrarTransferencia(id: number, feita_em: string): Promise<VendaDetalhe> {
    return http.post(`/api/vendas/${id}/transferencia/`, { feita_em });
  },

  // Veículos à venda (T-418, VEN-20 a VEN-23). O mostruário segue o seletor de filial (`X-Filial`, USR-07).
  mostruario(): Promise<Mostruario> {
    return http.get("/api/vendas/mostruario/");
  },

  /** PDF de um ou de vários, na ordem em que a tela mostra. A mensagem pronta vem em `Giro-Mensagem`. */
  pdfDoMostruario(veiculos: number[]): Promise<{ arquivo: Blob; mensagem: string | null }> {
    return chamarArquivo("POST", "/api/vendas/mostruario/pdf/", { veiculos });
  },

  /** Link de uma página só com os escolhidos que estão no site (`VEN-21`). */
  selecaoDoMostruario(veiculos: number[]): Promise<SelecaoDaVitrine> {
    return http.post("/api/vendas/mostruario/selecao/", { veiculos });
  },

  /** "No site" de um veículo; devolve o cartão. */
  noSite(id: number, no_site: boolean): Promise<CartaoDoMostruario> {
    return http.post(`/api/vendas/vitrine/veiculos/${id}/no-site/`, { no_site });
  },

  /** Devolve o mostruário inteiro: o destaque anterior e o novo mudam. */
  destacar(id: number): Promise<Mostruario> {
    return http.post(`/api/vendas/vitrine/veiculos/${id}/destacar/`, {});
  },

  vitrine(): Promise<ConfiguracaoDaVitrine> {
    return http.get("/api/vendas/vitrine/");
  },

  configurarVitrine(corpo: EdicaoDaVitrine): Promise<ConfiguracaoDaVitrine> {
    return http.patch("/api/vendas/vitrine/", corpo);
  },

  /** A chave "Site publicado". Devolve a faixa. */
  publicarVitrine(publicada: boolean): Promise<FaixaDaVitrine> {
    return http.post("/api/vendas/vitrine/publicacao/", { publicada });
  },
};
