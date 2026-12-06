// Vendas sem backend: a venda da locação com intenção de compra, já quitada (VEN-29, docs/api/vendas.md). Só ./api-falsa.ts importa este arquivo.
import { ErroApi } from "@/lib/api/tipos";
import type { FiltroDeVendas, ListaDeVendas, ModalidadesDaVenda, Venda } from "@/lib/api/tipos-vendas";
import { pausa, perfilAtualFalso } from "./falso";

export const VENDA_DA_QUITACAO: Venda = {
  id: 18,
  codigo: "VEN-0178",
  status: "vendida",
  origem: "locacao_compra",
  origem_rotulo: "Locação com compra",
  tipo_contrato: "locacao_compra",
  tipo_contrato_rotulo: "Locação com compra",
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
    assumir: { permitido: false, motivo: null },
    apagar_dados_interessado: { permitido: false, motivo: null, janela: null },
    trocar_vendedor: { permitido: false, motivo: null, janela: null },
  },
};

export const vendasFalso = {
  async modalidades(): Promise<ModalidadesDaVenda> {
    await pausa(100);
    return {
      mostrar: true,
      titulo: "Modalidade",
      padrao: "venda",
      opcoes: [
        { valor: "venda", rotulo: "Venda normal", ajuda: "Proposta, assinatura e pagamento da venda.", destino: null },
        { valor: "locacao_compra", rotulo: "Locação com intenção de compra", ajuda: "O cliente paga as parcelas e fica com o veículo ao quitar. Abre a Nova locação.", destino: "/locacoes/nova?tipo=intencao_compra" },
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
