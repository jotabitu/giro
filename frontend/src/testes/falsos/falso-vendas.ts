// Vendas sem backend: a venda da locação com intenção de compra, já quitada (VEN-29, docs/api/vendas.md). Só ./api-falsa.ts importa este arquivo.
import { ErroApi } from "@/lib/api/tipos";
import type { DefinirMetas, FiltroDeVendas, ListaDeVendas, ModalidadesDaVenda, QuadroDeMetas, ResumoDeVendas, Venda } from "@/lib/api/tipos-vendas";
import { pausa, perfilAtualFalso } from "./falso";

export const VENDA_DA_QUITACAO: Venda = {
  id: 18,
  codigo: "VEN-0178",
  status: "vendida",
  origem: "locacao_compra",
  origem_rotulo: "Locação com compra",
  tipo_contrato: "locacao_compra",
  tipo_contrato_rotulo: "Locação com compra",
  preco_tabela_travado: true,
  preco_tabela_digitado_por: null,
  modalidade: "locacao_compra",
  condicoes_compra: null,
  parcelamento: null,
  motivo_cancelamento: null,
  descricao: "Locação com compra da LOC-2901",
  cliente: { id: 1206, nome: "Lucas Ferreira" },
  veiculo: { id: 640, placa: "RTA2C55", modelo: "Honda CG 160 Fan" },
  filial: { id: 1, nome: "Filial Centro" },
  vendedor: { id: 3, nome: "Bruna Alves" },
  locacao: { id: 2901, codigo: "LOC-2901" },
  interessado: null,
  comprador_nome: "Lucas Ferreira",
  comprador_celular: "85988771203",
  valor: 1590000,
  preco_final_centavos: 1590000,
  forma: "",
  forma_texto: "entrada + 104× semanais",
  situacao_texto: "Vendida 07 out",
  motivo_perda: null,
  proposta_enviada_em: null,
  proposta_vence_em: null,
  ultimo_contato_em: null,
  perdida_em: null,
  comissao_centavos: null,
  vendida_em: "2028-10-10T13:20:00Z",
  transferencia: { feita_em: null, registrada_por: null, pendente: true },
  contrato_pdf_disponivel: false,
  origem_site: null,
  nome_no_site: null,
  acoes: {
    editar: false,
    enviar: false,
    registrar_resposta: false,
    pedir_aprovacao: false,
    perder: false,
    cancelar: false,
    registrar_transferencia: true,
    preparar_assinatura: false,
    cancelar_assinatura: false,
    copiar_link_contrato: false,
    reenviar_contrato: false,
    gerar_locacao: false,
    mudar_modalidade: false,
    assumir: { permitido: false, motivo: null },
    apagar_dados_interessado: { permitido: false, motivo: null, janela: null },
    trocar_vendedor: { permitido: false, motivo: null, janela: null },
  },
};

/** O caso de outubro de docs/regras/dados-de-teste.md, com a venda da locação com compra (VEN-29). */
export const RESUMO_DE_OUTUBRO: ResumoDeVendas = {
  mes: "2026-10-01",
  subtitulo: "Vendas de outubro · Filial Centro",
  funil: { interessados: 13, proposta: 6, negociacao: 3, vendido: 5 },
  conversao: { vendidas: 5, criadas: 13, pct: 38 },
  vendido: { quantidade: 5, soma_centavos: 4710000, comissao_centavos: 93600, ticket_centavos: 942000, vazio: null, mes_anterior: { quantidade: 4, soma_centavos: 5500000, ticket_centavos: 1375000 } },
  em_negociacao: { quantidade: 3, soma_centavos: 5606800, aguardando_aprovacao: 1, aguardando_texto: "desconto acima de 5%" },
  meta: { valor_centavos: 5000000, vendido_centavos: 4710000, pct: 94, faltam_dias: 24, texto: "94% de R$ 50.000,00 · faltam 24 dias" },
  transferencias_pendentes: 1,
  propostas_para_retornar: [],
  propostas_vazio: null,
  comissao_prevista: null,
};

export const METAS_DE_OUTUBRO: QuadroDeMetas = {
  filial: { id: 1, nome: "Filial Centro" },
  mes: "2026-10-01",
  vendedores: [
    { vendedor: { id: 3, nome: "Bruna Alves" }, valor_centavos: 5000000 },
    { vendedor: { id: 4, nome: "Felipe Nunes" }, valor_centavos: null },
  ],
  soma_centavos: 5000000,
  texto: "Defina a meta de cada vendedor da Filial Centro. Deixe em branco para ficar sem meta.",
  ajuda: "A meta da filial é a soma das metas dos vendedores e se atualiza ao salvar.",
};

export const vendasFalso = {
  async resumo(): Promise<ResumoDeVendas> {
    await pausa(100);
    return RESUMO_DE_OUTUBRO;
  },
  async metas(): Promise<QuadroDeMetas> {
    await pausa(100);
    return METAS_DE_OUTUBRO;
  },
  async definirMetas(corpo: DefinirMetas): Promise<QuadroDeMetas> {
    await pausa(100);
    const vendedores = METAS_DE_OUTUBRO.vendedores.map((v) => ({ ...v, valor_centavos: corpo.metas.find((m) => m.vendedor_id === v.vendedor.id)?.valor_centavos ?? null }));
    return { ...METAS_DE_OUTUBRO, vendedores };
  },
  async modalidades(): Promise<ModalidadesDaVenda> {
    await pausa(100);
    return {
      mostrar: true,
      titulo: "Modalidade",
      padrao: "venda",
      opcoes: [
        { valor: "venda", rotulo: "Venda normal", ajuda: "Proposta, assinatura e pagamento da venda." },
        { valor: "locacao_compra", rotulo: "Locação com intenção de compra", ajuda: "O cliente paga as parcelas e fica com o veículo ao quitar. A proposta leva as parcelas, e a locação sai daqui." },
      ],
    };
  },
  async listar(f: FiltroDeVendas = {}): Promise<ListaDeVendas> {
    await pausa(150);
    if (perfilAtualFalso() === "vistoriador") throw new ErroApi(403, "sem_permissao", "Você não tem permissão para ver as vendas");
    const todas = [VENDA_DA_QUITACAO].filter((v) => (!f.origem || v.origem === f.origem) && (!f.transferencia_pendente || v.transferencia.pendente));
    return { proximo: null, anterior: null, resultados: todas };
  },
};
