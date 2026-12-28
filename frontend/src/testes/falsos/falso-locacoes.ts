// DADOS FALSOS de locações enquanto a sessão real (T-011) não liga o app à API (contrato: docs/api/locacoes.md).
// Só ./index.ts importa este arquivo. A "API" decide situação, ações, valores, estimativas e erros; a tela só mostra.
// O formato das respostas é o do OpenAPI (tipos-locacoes.ts); os números vêm da carteira de outubro (hoje = 07 out 2026).
import { pausa, perfilAtualFalso } from "./falso";
import { ErroApi } from "@/lib/api/tipos";
import { tabelaDoVeiculoFalso, veiculosFalso } from "./falso-frota";
import { clientesFalso } from "./falso-clientes";
import { PLANOS_DA_TABELA } from "./falso-precos-veiculo";
import type {
  CompraDaLocacao,
  LinkDoContrato,
  AbaLocacoes,
  AvisoLocacao,
  EntradaDaLocacao,
  ExtraDeLocacao,
  SimulacaoDaLocacao,
  TiposDaNovaLocacao,
  FiltroLocacoes,
  FormaDevolucaoCancelamento,
  HistoricoDaLocacao,
  ListaLocacoes,
  LocacaoCompleta,
  CaucaoNaLinha,
  LocacaoResumo,
  ParcelaDaLocacao,
  ParcelaPrevista,
  ParaRetirar,
  PassoDaRetirada,
  PendenciasDaRetirada,
  PedidoDeCancelamento,
  Periodicidade,
  SimulacaoDaRenovacao,
  SimulacaoDoCancelamento,
  StatusLocacao,
  StatusParcela,
  TrocaCancelada,
  TrocaPedida,
} from "@/lib/api/tipos-locacoes";
import type { Perfil } from "@/lib/api/tipos";

const TAMANHO = 8;
export const AGORA_DO_SEED = "2026-10-07T15:30:00Z";
const DIA = 86_400_000;

type Corpo = {
  /** Valor do período (semana ou mês) e caução, em centavos. */
  periodoCentavos: number;
  diariaCentavos: number;
  caucaoCentavos: number;
  kmSaida: number | null;
  contrato: { status: "gerado" | "enviado" | "assinado"; modelo: string; assinadoEm: string | null } | null;
};

type Semente = {
  id: number;
  status: StatusLocacao;
  cliente: { id: number; nome: string };
  veiculo: { id: number; modelo: string; placa: string; tipo: "moto" | "carro" };
  periodicidade: Periodicidade;
  inicio: string;
  fim: string;
  situacao: LocacaoResumo["situacao"];
  pagamento: Omit<NonNullable<LocacaoResumo["pagamento"]>, "pago_centavos" | "caucao">;
  acao: LocacaoResumo["acao_principal"];
  sinais?: Partial<LocacaoResumo["sinais"]>;
  corpo: Corpo;
  parcelas: [tipo: "parcela" | "caucao", vencimento: string, valor: number, status: StatusParcela, forma?: string][];
  extras?: string[];
  desconto?: string;
  cancelamento?: { status: "pendente" | "aprovado"; data: string; multa: number; credito: number; devolver: number; motivo: string; porAtraso?: boolean };
  trocaPendente?: boolean;
  /** Dados da troca pendente; `saidaConcluida` simula a entrega do veículo novo (409 `troca_saida_concluida`). */
  troca?: { id: number; motivo: string; novo: { id: number; modelo: string; placa: string }; saidaConcluida: boolean };
  /** Diferença do período de uma troca já concluída (acerto da devolução, LOC-09); negativa é crédito. */
  diferencaTrocaCentavos?: number;
  eventos: [em: string, rotulo: string, detalhe: string][];
  devolucaoId?: number | null;
  /** LOC-17: retirada pelo botão "Registrar retirada" (a assinatura ou o 1º pagamento podem ter ficado para depois). */
  retiradaAMao?: boolean;
  /** Formulário do rascunho (o que o PATCH e o POST guardam). */
  entrada?: EntradaDaLocacao;
  /** LOC-16: locação com intenção de compra. A API monta `andamento`; o falso imita só o que o teste confere. */
  compra?: {
    plano: { id: number; nome: string };
    total: number;
    valorCentavos: number;
    ultimaCentavos: number;
    faltaParaQuitar?: { conta_id: number | null; rotulo: string; valor_centavos?: number }[];
    quitadaEm?: string;
    vendaId?: number;
    transferenciaEm?: string;
  };
};

/** Planos de compra (LOC-16): o seed do CA-420-01. A tela Precos e a Nova locação leem daqui. */
/** Plano de compra do seed (CA-420-01), só para a simulação do falso: a rota `/api/planos-compra/` saiu na T-522 (ADR 0043). */
type PlanoDeCompra = { id: number; nome: string; categoria: { id: number; nome: string }; periodicidade: "semanal" | "mensal"; parcelas: number; valor_parcela_centavos: number; condicoes: string; caucao_centavos: number; ultima_parcela_centavos: number; locacoes_ativas: number; ativo: boolean };
export const PLANOS_COMPRA: PlanoDeCompra[] = [
  { id: 3, nome: "Compra Street 24 meses", categoria: { id: 2, nome: "Street 150–160" }, periodicidade: "mensal", parcelas: 24, valor_parcela_centavos: 119000, condicoes: "", caucao_centavos: 30000, ultima_parcela_centavos: 89000, locacoes_ativas: 1, ativo: true },
  { id: 4, nome: "Compra Urbana 24 meses", categoria: { id: 1, nome: "Urbana 110–125" }, periodicidade: "mensal", parcelas: 24, valor_parcela_centavos: 99000, condicoes: "", caucao_centavos: 30000, ultima_parcela_centavos: 69000, locacoes_ativas: 0, ativo: true },
];

/** LOC-16: sem modelo publicado de `locacao_compra`, a confirmação é recusada (CA-420-03). Os testes ligam e desligam. */
export const modeloDeCompra = { publicado: true };

const SEMENTES: Semente[] = [
  {
    id: 2790, status: "devolucao_atrasada", cliente: { id: 1203, nome: "Rafael Sousa" }, veiculo: { id: 511, modelo: "Honda Pop 110i", placa: "PQD6E21", tipo: "moto" },
    periodicidade: "semanal", inicio: "2026-09-05T12:00:00Z", fim: "2026-09-12T12:00:00Z",
    situacao: { codigo: "devolucao_atrasada", rotulo: "Devolução atrasada 25 dias", tom: "perigo" },
    pagamento: { rotulo: "R$ 1.347,00 em aberto", tom: "alerta", em_aberto_centavos: 134700 },
    acao: { codigo: "cobrar", rotulo: "Cobrar" }, sinais: { pagamento_atrasado: true },
    corpo: { periodoCentavos: 23900, diariaCentavos: 3990, caucaoCentavos: 20000, kmSaida: 9120, contrato: { status: "assinado", modelo: "Locação semanal", assinadoEm: "2026-09-05T12:20:00Z" } },
    parcelas: [["parcela", "2026-09-05", 23900, "paga", "pix"], ["parcela", "2026-09-12", 44900, "atrasada"], ["parcela", "2026-09-19", 44900, "atrasada"], ["parcela", "2026-09-26", 44900, "atrasada"], ["caucao", "2026-09-05", 20000, "paga", "pix"]],
    eventos: [["2026-09-05T12:05:00Z", "Locação criada por Bruna Alves", ""], ["2026-09-05T12:20:00Z", "Contrato assinado pelo cliente", "assinatura no celular · IP registrado"], ["2026-09-12T12:00:00Z", "Devolução prevista", "não devolveu"]],
  },
  {
    id: 2841, status: "ativa", cliente: { id: 1208, nome: "Carlos Menezes" }, veiculo: { id: 501, modelo: "Honda CG 160 Fan", placa: "QXA4B21", tipo: "moto" },
    periodicidade: "semanal", inicio: "2026-09-23T12:00:00Z", fim: "2026-10-28T21:00:00Z",
    situacao: { codigo: "pagamento_atrasado", rotulo: "Parcela 2 atrasada", tom: "alerta" },
    pagamento: { rotulo: "R$ 299,40 em aberto", tom: "alerta", em_aberto_centavos: 29940 },
    acao: { codigo: "cobrar", rotulo: "Cobrar" }, sinais: { pagamento_atrasado: true },
    corpo: { periodoCentavos: 29940, diariaCentavos: 5490, caucaoCentavos: 30000, kmSaida: 17210, contrato: { status: "assinado", modelo: "Locação semanal", assinadoEm: "2026-09-23T12:30:00Z" } },
    parcelas: [["parcela", "2026-09-23", 29940, "paga", "pix"], ["parcela", "2026-09-30", 29940, "atrasada"], ["parcela", "2026-10-07", 29940, "vence_hoje"], ["parcela", "2026-10-14", 29940, "aberta"], ["parcela", "2026-10-21", 29940, "aberta"], ["caucao", "2026-09-23", 30000, "paga", "pix"]],
    eventos: [["2026-09-23T12:05:00Z", "Locação criada por Rodrigo Pinheiro", ""], ["2026-09-23T12:15:00Z", "Vistoria de saída · 12 fotos", "João Silva · 17.210 km · tanque 4/4"], ["2026-09-23T12:30:00Z", "Contrato assinado pelo cliente", "assinatura no celular · IP registrado"], ["2026-09-23T13:00:00Z", "Pagamento da 1ª semana", "Pix"]],
  },
  {
    id: 2836, status: "ativa", cliente: { id: 1201, nome: "Juliana Rocha" }, veiculo: { id: 502, modelo: "Yamaha Factor 150", placa: "PNB7C04", tipo: "moto" },
    periodicidade: "semanal", inicio: "2026-09-30T12:10:00Z", fim: "2026-10-14T21:00:00Z",
    situacao: { codigo: "ativa", rotulo: "Ativa", tom: "sucesso" },
    pagamento: { rotulo: "Pago", tom: "sucesso", em_aberto_centavos: 0 },
    acao: { codigo: "abrir", rotulo: "Abrir" },
    corpo: { periodoCentavos: 32900, diariaCentavos: 5490, caucaoCentavos: 30000, kmSaida: 18402, contrato: { status: "assinado", modelo: "Locação semanal", assinadoEm: "2026-09-30T12:31:00Z" } },
    parcelas: [["parcela", "2026-09-30", 32900, "paga", "pix"], ["parcela", "2026-10-07", 32900, "paga", "pix"], ["caucao", "2026-09-30", 30000, "paga", "pix"]],
    extras: ["Capacete extra"],
    eventos: [
      ["2026-09-30T12:10:00Z", "Locação criada por Bruna Alves", ""],
      ["2026-09-30T12:25:00Z", "Vistoria de saída · 12 fotos", "João Silva · 18.402 km · tanque 4/4"],
      ["2026-09-30T12:31:00Z", "Contrato assinado pela cliente", "assinatura no celular · IP registrado"],
      ["2026-10-07T11:02:00Z", "Pagamento da 2ª semana", "Pix"],
    ],
  },
  {
    id: 2850, status: "ativa", cliente: { id: 1215, nome: "Marcos Viana" }, veiculo: { id: 512, modelo: "Honda Biz 125", placa: "RJD5B38", tipo: "moto" },
    periodicidade: "mensal", inicio: "2026-10-01T12:00:00Z", fim: "2026-10-31T12:00:00Z",
    situacao: { codigo: "ativa", rotulo: "Ativa", tom: "sucesso" },
    pagamento: { rotulo: "Pix automático", tom: "sucesso", em_aberto_centavos: 0 },
    acao: { codigo: "abrir", rotulo: "Abrir" },
    corpo: { periodoCentavos: 89900, diariaCentavos: 4490, caucaoCentavos: 20000, kmSaida: 7210, contrato: { status: "assinado", modelo: "Locação mensal", assinadoEm: "2026-10-01T12:20:00Z" } },
    parcelas: [["parcela", "2026-10-01", 89900, "paga", "pix_automatico"], ["caucao", "2026-10-01", 20000, "paga", "pix"]],
    eventos: [["2026-10-01T12:00:00Z", "Locação criada por Bruna Alves", ""], ["2026-10-01T12:20:00Z", "Contrato assinado pelo cliente", "assinatura no celular · IP registrado"]],
  },
  {
    id: 2856, status: "aguardando_retirada", cliente: { id: 1206, nome: "Lucas Ferreira" }, veiculo: { id: 504, modelo: "Honda CG 160 Fan", placa: "SAK1D39", tipo: "moto" },
    periodicidade: "semanal", inicio: "2026-10-07T12:30:00Z", fim: "2026-10-14T12:30:00Z",
    situacao: { codigo: "aguardando_assinatura", rotulo: "Aguardando assinatura", tom: "neutro" },
    pagamento: { rotulo: "Falta R$ 300,00 · caução", tom: "alerta", em_aberto_centavos: 0 },
    acao: { codigo: "abrir", rotulo: "Abrir" },
    corpo: { periodoCentavos: 32900, diariaCentavos: 5490, caucaoCentavos: 30000, kmSaida: null, contrato: { status: "enviado", modelo: "Locação semanal", assinadoEm: null } },
    parcelas: [["parcela", "2026-10-07", 32900, "paga", "pix"], ["caucao", "2026-10-07", 30000, "aberta"]],
    eventos: [["2026-10-07T12:05:00Z", "Locação criada por Bruna Alves", ""], ["2026-10-07T12:10:00Z", "Contrato enviado por WhatsApp", "aguardando assinatura"]],
  },
  {
    id: 2812, status: "ativa", cliente: { id: 1209, nome: "Patrícia Gomes" }, veiculo: { id: 508, modelo: "Yamaha NMax 160", placa: "SBC0J44", tipo: "moto" },
    periodicidade: "mensal", inicio: "2026-09-15T12:00:00Z", fim: "2026-10-15T12:00:00Z",
    situacao: { codigo: "cancelamento_pendente", rotulo: "Pedido de cancelamento", tom: "alerta" },
    pagamento: { rotulo: "Multa R$ 84,80", tom: "neutro", em_aberto_centavos: 0 },
    acao: { codigo: "abrir", rotulo: "Abrir" }, sinais: { cancelamento_pendente: true },
    corpo: { periodoCentavos: 159000, diariaCentavos: 6990, caucaoCentavos: 50000, kmSaida: 5120, contrato: { status: "assinado", modelo: "Locação mensal", assinadoEm: "2026-09-15T12:20:00Z" } },
    parcelas: [["parcela", "2026-09-15", 159000, "paga", "pix"], ["caucao", "2026-09-15", 50000, "paga", "pix"]],
    cancelamento: { status: "pendente", data: "2026-10-07", multa: 8480, credito: 37100, devolver: 28620, motivo: "Cliente mudou de cidade" },
    eventos: [["2026-09-15T12:00:00Z", "Locação criada por Bruna Alves", ""], ["2026-10-07T14:10:00Z", "Pedido de cancelamento", "Bruna Alves · aguardando o gerente"]],
  },
  {
    id: 2848, status: "ativa", cliente: { id: 1214, nome: "Diego Martins" }, veiculo: { id: 513, modelo: "Renault Kwid Zen", placa: "RKP3D26", tipo: "carro" },
    periodicidade: "diaria", inicio: "2026-10-06T12:00:00Z", fim: "2026-10-10T12:00:00Z",
    situacao: { codigo: "ativa", rotulo: "Ativa", tom: "sucesso" },
    pagamento: { rotulo: "Cartão", tom: "sucesso", em_aberto_centavos: 0 },
    acao: { codigo: "abrir", rotulo: "Abrir" },
    corpo: { periodoCentavos: 10900, diariaCentavos: 10900, caucaoCentavos: 80000, kmSaida: 52100, contrato: { status: "assinado", modelo: "Locação diária", assinadoEm: "2026-10-06T12:20:00Z" } },
    parcelas: [["parcela", "2026-10-06", 43600, "paga", "cartao"], ["caucao", "2026-10-06", 80000, "paga", "cartao"]],
    eventos: [["2026-10-06T12:00:00Z", "Locação criada por Rodrigo Pinheiro", ""], ["2026-10-06T12:20:00Z", "Contrato assinado pelo cliente", "assinatura no celular · IP registrado"]],
  },
];

/** LOC-2870 (compra ativa, parcela 6 atrasada) e LOC-2901 (quitada, falta a transferência): fora da lista, abertas pelo id. */
const SEMENTES_COMPRA: Semente[] = [
  {
    id: 2870, status: "ativa", cliente: { id: 1210, nome: "Marcelo Tavares" }, veiculo: { id: 504, modelo: "Honda CG 160 Fan", placa: "SAK1D39", tipo: "moto" },
    periodicidade: "mensal", inicio: "2026-06-05T12:00:00Z", fim: "2028-06-05T12:00:00Z",
    situacao: { codigo: "pagamento_atrasado", rotulo: "Parcela 6 atrasada", tom: "alerta" },
    pagamento: { rotulo: "R$ 1.190,00 em aberto", tom: "alerta", em_aberto_centavos: 119000 },
    acao: { codigo: "cobrar", rotulo: "Cobrar" }, sinais: { pagamento_atrasado: true },
    corpo: { periodoCentavos: 119000, diariaCentavos: 5490, caucaoCentavos: 30000, kmSaida: 3120, contrato: { status: "assinado", modelo: "Locação com intenção de compra", assinadoEm: "2026-06-05T12:31:00Z" } },
    parcelas: [["parcela", "2026-09-05", 119000, "paga", "pix"], ["parcela", "2026-10-05", 119000, "paga", "pix"], ["parcela", "2026-11-05", 119000, "atrasada"], ["parcela", "2028-05-05", 89000, "aberta"], ["caucao", "2026-06-05", 30000, "paga", "pix"]],
    compra: { plano: { id: 3, nome: "Compra Street 24 meses" }, total: 24, valorCentavos: 119000, ultimaCentavos: 89000 },
    eventos: [["2026-06-05T12:10:00Z", "Locação criada por Bruna Alves", ""], ["2026-06-05T12:31:00Z", "Contrato assinado pelo cliente", "assinatura no celular · IP registrado"]],
  },
  {
    id: 2901, status: "encerrada", cliente: { id: 1206, nome: "Lucas Ferreira" }, veiculo: { id: 640, modelo: "Honda CG 160 Fan", placa: "RTA2C55", tipo: "moto" },
    periodicidade: "mensal", inicio: "2026-11-10T13:00:00Z", fim: "2028-11-10T13:00:00Z",
    situacao: { codigo: "quitada", rotulo: "Quitada", tom: "sucesso" },
    pagamento: { rotulo: "Pago", tom: "sucesso", em_aberto_centavos: 0 },
    acao: { codigo: "abrir", rotulo: "Abrir" },
    corpo: { periodoCentavos: 119000, diariaCentavos: 5490, caucaoCentavos: 30000, kmSaida: 3120, contrato: { status: "assinado", modelo: "Locação com intenção de compra", assinadoEm: "2026-11-10T12:31:00Z" } },
    parcelas: [["parcela", "2028-08-10", 119000, "paga", "pix"], ["parcela", "2028-09-10", 119000, "paga", "pix"], ["parcela", "2028-10-10", 89000, "paga", "pix"], ["caucao", "2026-11-10", 30000, "paga", "pix"]],
    compra: { plano: { id: 3, nome: "Compra Street 24 meses" }, total: 24, valorCentavos: 119000, ultimaCentavos: 89000, quitadaEm: "2028-10-10T13:20:00Z", vendaId: 18 },
    eventos: [["2026-11-10T12:10:00Z", "Locação criada por Bruna Alves", ""], ["2028-10-10T13:20:00Z", "Locação quitada", "veículo vendido"]],
  },
];

const ROTULO_PERIODICIDADE: Record<Periodicidade, string> = { diaria: "diária", semanal: "semana", quinzenal: "quinzena", mensal: "mês" };
const FORMA: Record<string, string> = { pix: "pix", pix_automatico: "pix_automatico", cartao: "cartao" };
const VENDEDOR = { id: 3, nome: "Bruna Alves" };
const FILIAL = { id: 1, nome: "Filial Centro" };

const ativa = (s: Semente) => s.status === "ativa" || s.status === "devolucao_atrasada";

function acoesDe(s: Semente, perfil: Perfil | null) {
  const cria = perfil === "administrador" || perfil === "gerente" || perfil === "vendedor";
  const emCurso = !!s.cancelamento;
  const cancelar: "direto" | "pedir" | false =
    perfil === "administrador" || perfil === "gerente" ? "direto" : perfil === "vendedor" ? "pedir" : false;
  return {
    editar: cria && s.status === "rascunho",
    confirmar: cria && s.status === "rascunho",
    renovar: cria && ativa(s) && !emCurso && !s.compra,
    registrar_devolucao: ativa(s),
    trocar_veiculo: cria && s.status === "ativa" && !emCurso && !s.trocaPendente && !s.compra,
    encerrar_por_atraso: (perfil === "administrador" || perfil === "gerente") && !!s.compra && s.status === "ativa" && !!s.sinais?.pagamento_atrasado && !emCurso,
    cancelar_troca: cria && ativa(s) && !!s.trocaPendente && !s.troca?.saidaConcluida,
    cancelar: s.status === "encerrada" || s.status === "cancelada" || emCurso || s.trocaPendente ? (false as const) : cancelar,
    gerar_contrato: cria && s.status === "aguardando_retirada" && !emCurso && !s.corpo.contrato,
    imprimir_contrato: !!s.corpo.contrato && perfil !== "vistoriador",
    reenviar_contrato: !!s.corpo.contrato && perfil !== "vistoriador",
    copiar_link_contrato: !!s.corpo.contrato && s.corpo.contrato.status !== "assinado" && (perfil === "administrador" || perfil === "gerente" || perfil === "vendedor"),
    continuar_vistoria: false,
    receber: false,
    registrar_retirada: (perfil === "administrador" || perfil === "gerente") && s.status === "aguardando_retirada",
  };
}

const recebe = (perfil: Perfil | null) => perfil === "administrador" || perfil === "gerente" || perfil === "vendedor" || perfil === "financeiro";
const NOME_DA_PRIMEIRA: Record<Periodicidade, string> = { diaria: "diárias", semanal: "1ª semana", quinzenal: "1ª quinzena", mensal: "1º mês" };

/** Os passos do "Para retirar" (LOC-17), com os textos que a API manda: a tela só mostra. */
function passosDaRetirada(s: Semente, perfil: Perfil | null): PassoDaRetirada[] {
  const cria = perfil === "administrador" || perfil === "gerente" || perfil === "vendedor";
  const vistoriaFeita = s.corpo.kmSaida !== null;
  const c = s.corpo.contrato;
  const [primeira, caucao] = [s.parcelas.find((p) => p[0] === "parcela"), s.parcelas.find((p) => p[0] === "caucao")];
  const abertas = [primeira, caucao].filter((p): p is NonNullable<typeof p> => !!p && p[3] !== "paga");
  const totalPrimeiro = (primeira?.[2] ?? 0) + (caucao?.[2] ?? 0);
  const faltando = abertas.reduce((a, p) => a + p[2], 0);
  const partes = abertas.map((p) => `${p[0] === "caucao" ? "caução" : NOME_DA_PRIMEIRA[s.periodicidade]} ${reais(p[2])}`).join(" e ");
  const semValores = perfil === "vistoriador";
  return [
    vistoriaFeita
      ? { codigo: "vistoria_saida", feito: true, texto: "Feita em 07 out, 09:20", acoes: [] }
      : { codigo: "vistoria_saida", feito: false, texto: "Falta a vistoria de saída", acoes: perfil === "financeiro" ? [] : [{ codigo: "continuar_vistoria", rotulo: "Fazer vistoria de saída" }] },
    c?.status === "assinado"
      ? { codigo: "contrato", feito: true, texto: "Assinado em 07 out, 10:05", acoes: [] }
      : c
        ? { codigo: "contrato", feito: false, texto: "Falta a assinatura do cliente", acoes: cria ? [{ codigo: "reenviar_contrato", rotulo: "Reenviar" }, { codigo: "copiar_link_contrato", rotulo: "Copiar link para assinar" }] : [] }
        : { codigo: "contrato", feito: false, texto: "Falta enviar o contrato", acoes: cria ? [{ codigo: "gerar_contrato", rotulo: "Enviar contrato" }] : [] },
    abertas.length === 0
      ? { codigo: "pagamento", feito: true, texto: semValores ? "Pago em 07 out" : `Pago em 07 out · ${reais(totalPrimeiro)}`, acoes: [] }
      : { codigo: "pagamento", feito: false, texto: semValores ? "Falta o 1º pagamento" : `Falta receber ${reais(faltando)}: ${partes}`, acoes: [] },
  ];
}

function paraRetirar(s: Semente, perfil: Perfil | null): ParaRetirar | null {
  if (s.status !== "aguardando_retirada") return null;
  const passos = passosDaRetirada(s, perfil);
  const vistoria = passos[0]?.feito ?? false;
  const podeRegistrar = perfil === "administrador" || perfil === "gerente";
  return {
    passos,
    prazo: "Retire até 10 out. Sem retirada, a locação é cancelada em 11 out.",
    registrar_retirada: podeRegistrar
      ? {
          rotulo: "Registrar retirada",
          disponivel: vistoria,
          aviso: vistoria ? null : "Faça a vistoria de saída antes da retirada.",
          titulo: "Registrar retirada?",
          faltas: passos.filter((p) => !p.feito).map((p) => p.texto),
          motivo_obrigatorio: "Informe o motivo.",
        }
      : null,
  };
}

function pendenciasDaRetirada(s: Semente, perfil: Perfil | null): PendenciasDaRetirada | null {
  if (!s.retiradaAMao || !ativa(s)) return null;
  const passos = passosDaRetirada(s, perfil).filter((p) => p.codigo !== "vistoria_saida" && !p.feito);
  return passos.length > 0 ? { passos } : null;
}

/** Como a API: só na locação em andamento com caução; sai depois do acerto (LOC-17, T-456). */
function caucaoNaLinha(s: Semente): CaucaoNaLinha | null {
  const caucoes = s.parcelas.filter((p) => p[0] === "caucao" && p[3] !== "cancelada");
  if (caucoes.length === 0 || !["aguardando_retirada", "ativa", "devolucao_atrasada"].includes(s.status)) return null;
  const valor = caucoes.reduce((a, p) => a + p[2], 0);
  const paga = caucoes.every((p) => p[3] === "paga");
  return { rotulo: `Caução ${reais(valor)} · ${paga ? "paga" : "em aberto"}`, tom: paga ? "sucesso" : "alerta", valor_centavos: valor, paga };
}

function resumo(s: Semente): LocacaoResumo {
  return {
    id: s.id,
    codigo: `LOC-${s.id}`,
    status: s.status,
    cliente: s.cliente,
    veiculo: s.veiculo,
    periodicidade: s.periodicidade,
    plano_especial: null,
    tipo: s.compra ? "intencao_compra" : "comum",
    tipo_rotulo: s.compra ? "Com intenção de compra" : null,
    inicio: s.inicio,
    fim_previsto: s.fim,
    sinais: { pagamento_atrasado: false, devolve_hoje: false, cancelamento_pendente: false, ...s.sinais },
    situacao: s.situacao,
    // Contas pagas sem a caução, como a API (T-129); a caução com o texto dela (LOC-17, T-456).
    pagamento: { ...s.pagamento, pago_centavos: s.parcelas.filter((p) => p[0] !== "caucao" && p[3] === "paga").reduce((a, p) => a + p[2], 0), caucao: caucaoNaLinha(s) },
    acao_principal: s.acao,
  };
}

function parcelas(s: Semente, perfil: Perfil | null): ParcelaDaLocacao[] {
  const total = s.parcelas.filter((p) => p[0] === "parcela").length;
  // LOC-16: com compra, a última parcela com valor leva "caução abatida" e entra a parcela de R$ 0,00 sem conta, antes da caução (CA-420-14).
  const ultima = s.compra ? s.parcelas.map((p) => p[0]).lastIndexOf("parcela") : -1;
  const caucaoPaga = s.parcelas.some((p) => p[0] === "caucao" && p[3] === "paga");
  let n = 0;
  const linhas: ParcelaDaLocacao[] = s.parcelas.map(([tipo, vencimento, valor, status, forma], i) => ({
    id: s.id * 10 + i,
    conta_id: s.id * 10 + i,
    paga_com_caucao: false,
    tipo,
    rotulo: tipo === "caucao" ? "Caução" : `Parcela ${n + 1}`,
    valor_hoje_centavos: valor,
    acoes: { receber: status !== "paga" && recebe(perfil) },
    numero: tipo === "parcela" ? ++n : null,
    total_parcelas: tipo === "parcela" ? total : null,
    vencimento,
    valor_centavos: valor,
    status,
    forma: forma ? (FORMA[forma] ?? forma) : null,
    pago_em: status === "paga" ? `${vencimento}T12:30:00Z` : null,
    observacao: tipo === "caucao" ? "Devolver na entrega" : i === ultima ? "caução abatida" : null,
  }));
  if (ultima < 0) return linhas;
  const u = linhas[ultima]!;
  const zero: ParcelaDaLocacao = {
    ...u,
    id: null,
    conta_id: null,
    paga_com_caucao: true,
    rotulo: `Parcela ${total + 1} de ${total + 1}`,
    numero: total + 1,
    total_parcelas: total + 1,
    valor_centavos: 0,
    valor_hoje_centavos: 0,
    acoes: { receber: false },
    status: caucaoPaga ? "paga" : "aberta",
    forma: null,
    pago_em: caucaoPaga ? u.pago_em : null,
    observacao: caucaoPaga ? "paga com a caução" : "será paga com a caução",
  };
  return [...linhas.slice(0, ultima + 1), zero, ...linhas.slice(ultima + 1)];
}

/** LOC-16 (T-543 · 16): o aviso da última parcela de R$ 0,00, com o número da API; sem essa linha, `null`. */
function avisoDaUltima(ps: ParcelaDaLocacao[]): string | null {
  const zero = ps.find((p) => p.paga_com_caucao);
  return zero ? `A parcela ${zero.numero} é de R$ 0,00 e não gera cobrança: a caução paga essa parcela, e a sobra volta para o cliente na quitação.` : null;
}

/** O bloco `compra` do detalhe (LOC-16): os textos de `andamento` são os da API (docs/api/locacoes.md); o vistoriador não recebe valores. */
function compraDe(s: Semente, ps: ParcelaDaLocacao[], vistoriador: boolean): CompraDaLocacao | null {
  const c = s.compra;
  if (!c) return null;
  const pagas = ps.filter((p) => p.tipo === "parcela" && !p.paga_com_caucao && p.status === "paga").length;
  const perfil = perfilAtualFalso();
  const br = (iso: string) => iso.slice(0, 10).split("-").reverse().join("/");
  let andamento: string;
  if (c.quitadaEm) andamento = c.transferenciaEm ? `Quitada em ${br(c.quitadaEm)} · transferência feita em ${br(c.transferenciaEm)}` : `Quitada em ${br(c.quitadaEm)} · falta a transferência no Detran`;
  else if (c.faltaParaQuitar?.length) andamento = `${c.total} de ${c.total} parcelas pagas · faltam as contas abaixo para a transferência`;
  else if (c.total - pagas === 1) andamento = `Parcela ${pagas} de ${c.total} · falta 1 para a transferência`;
  else andamento = `Parcela ${pagas} de ${c.total} · faltam ${c.total - pagas} para a transferência`;
  const pode = perfil === "administrador" || perfil === "gerente";
  return {
    plano: c.plano,
    periodicidade: s.periodicidade,
    parcelas_total: c.total,
    parcelas_pagas: pagas,
    ...(vistoriador ? {} : { valor_parcela_centavos: c.valorCentavos, ultima_parcela_centavos: c.ultimaCentavos, sobra_caucao_centavos: 0 }),
    andamento,
    falta_para_quitar: c.faltaParaQuitar ?? [],
    aviso_ultima_parcela: avisoDaUltima(ps),
    quitada_em: c.quitadaEm ?? null,
    venda: c.vendaId
      ? { id: c.vendaId, codigo: "VEN-0178", transferencia: { feita_em: c.transferenciaEm ?? null, registrada_por: c.transferenciaEm ? { id: 2, nome: "Rodrigo Pinheiro" } : null, pendente: !c.transferenciaEm }, acoes: { registrar_transferencia: pode && !c.transferenciaEm } }
      : null,
  };
}

function detalhe(s: Semente): LocacaoCompleta {
  const perfil = perfilAtualFalso();
  const vistoriador = perfil === "vistoriador";
  const ps = parcelas(s, perfil);
  const pago = ps.filter((p) => p.status === "paga").reduce((a, p) => a + p.valor_centavos, 0);
  const faltam = Math.round((Date.parse(s.fim) - Date.parse(AGORA_DO_SEED)) / 60000);
  const periodos = Math.max(1, Math.round((Date.parse(s.fim) - Date.parse(s.inicio)) / (s.periodicidade === "diaria" ? DIA : s.periodicidade === "semanal" ? 7 * DIA : 30 * DIA)));
  const base: LocacaoCompleta = {
    ...resumo(s),
    cliente: { ...s.cliente, celular: null, cnh_categoria: null, ficha_liberada: !vistoriador },
    filial: FILIAL,
    vendedor: VENDEDOR,
    // O falso imita o campo da API (LOC-12): início + 3 dias; a tela não mostra nem calcula.
    prazo_retirada: s.status === "aguardando_retirada" ? { ultimo_dia: dia(Date.parse(s.inicio) + 3 * DIA), cancela_em: dia(Date.parse(s.inicio) + 4 * DIA) } : null,
    periodos,
    precos: {
      valor_periodo_centavos: s.corpo.periodoCentavos,
      diaria_centavos: s.corpo.diariaCentavos,
      caucao_centavos: s.corpo.caucaoCentavos,
      desconto_pct: s.desconto ?? "0.00",
      assinado_em_preco_de: s.inicio.slice(0, 10),
      caucao_parcelas: 1,
      multa_minima_centavos: s.corpo.diariaCentavos,
      franquia_km: null,
      km_excedente_centavos: 0,
    },
    desconto: null,
    extras: (s.extras ?? []).map((nome, i) => ({ id: EXTRAS.find((x) => x.nome === nome)?.id ?? i + 1, nome, quantidade: 1, valor_centavos: 0, cobranca: "por_periodo" })),
    km_saida: s.corpo.kmSaida,
    km_livre: true,
    forma_pagamento: s.parcelas.find((p) => p[4])?.[4] ?? "pix",
    parcelamento_mensal: null,
    primeiro_vencimento: s.inicio.slice(0, 10),
    condicoes: {
      vistoria_saida_ok_em: s.corpo.kmSaida ? s.inicio : null,
      contrato_assinado_em: s.corpo.contrato?.assinadoEm ?? null,
      primeiro_pagamento_em: ps.some((p) => p.status === "paga") && ps.filter((p) => p.tipo === "caucao").every((p) => p.status === "paga") ? s.inicio : null,
    },
    parcelas: ps,
    total_pago_centavos: pago,
    contrato: s.corpo.contrato
      ? { id: s.id + 100, status: s.corpo.contrato.status, modelo: s.corpo.contrato.modelo, versao: 3, enviado_em: s.inicio, assinado_em: s.corpo.contrato.assinadoEm, pdf_disponivel: s.corpo.contrato.status === "assinado" }
      : null,
    devolucao: {
      prevista_para: s.fim,
      faltam_minutos: faltam,
      aviso_atraso: `Se atrasar, cobra R$ ${(s.corpo.diariaCentavos / 100).toFixed(2).replace(".", ",")} por dia a mais (diária)`,
      devolucao_id: s.devolucaoId ?? null,
    },
    para_retirar: paraRetirar(s, perfil),
    pendencias_retirada: pendenciasDaRetirada(s, perfil),
    trechos: [{ veiculo: s.veiculo.placa, inicio: s.inicio, fim: null }],
    cancelamento: s.cancelamento
      ? {
          status: s.cancelamento.status,
          pedido_aprovacao_id: 88,
          antes_da_retirada: false,
          automatico: false,
          por_atraso: s.cancelamento.porAtraso ?? false,
          data: s.cancelamento.data,
          multa_centavos: s.cancelamento.multa,
          credito_centavos: s.cancelamento.credito,
          devolver_centavos: s.cancelamento.devolver,
          cobrar_centavos: 0,
          motivo: s.cancelamento.motivo,
        }
      : null,
    troca: s.trocaPendente && s.troca
      ? {
          id: s.troca.id,
          status: "pendente",
          motivo: s.troca.motivo,
          pedida_em: AGORA_DO_SEED,
          veiculo_antigo: { id: s.veiculo.id, placa: s.veiculo.placa, modelo: s.veiculo.modelo },
          veiculo_novo: s.troca.novo,
          devolucao_vistoria: { id: s.troca.id + 1, status: "rascunho" },
          saida_vistoria: { id: s.troca.id + 2, status: s.troca.saidaConcluida ? "concluida" : "rascunho" },
          ...(vistoriador ? {} : { preco: { valor_periodo_centavos: s.corpo.periodoCentavos, diaria_centavos: s.corpo.diariaCentavos, caucao_centavos: s.corpo.caucaoCentavos, preco_do_dia: "2026-10-07" } }),
        }
      : null,
    acoes: acoesDe(s, perfil),
    compra: compraDe(s, ps, vistoriador),
    compra_desligada: null, // LOC-18: só no rascunho com compra com a chave desligada
  };
  if (!vistoriador) return base;
  // O vistoriador não recebe nenhum valor: sem pagamento, preços, parcelas, extras nem desconto (docs/api/locacoes.md).
  const sem: Partial<LocacaoCompleta> = { ...base };
  delete sem.pagamento;
  delete sem.precos;
  delete sem.desconto;
  delete sem.extras;
  delete sem.parcelas;
  delete sem.total_pago_centavos;
  return sem as LocacaoCompleta;
}

function achar(id: number): Semente {
  const s = SEMENTES.find((x) => x.id === id) ?? SEMENTES_COMPRA.find((x) => x.id === id);
  if (!s) throw new ErroApi(404, "nao_encontrado", "Locação não encontrada");
  return s;
}

function exigirCria() {
  const p = perfilAtualFalso();
  if (p !== "administrador" && p !== "gerente" && p !== "vendedor") throw new ErroApi(403, "sem_permissao", "Você não tem permissão para esta ação");
}

const iso = (ms: number) => new Date(ms).toISOString();
const dia = (ms: number) => new Date(ms - 3 * 3600_000).toISOString().slice(0, 10);

/** Fim e parcelas de `periodos` períodos a partir de `de` (o fim previsto atual), ao preço de hoje. */
function parcelasDe(s: Semente, periodos: number): { fim: string; parcelas: ParcelaPrevista[] } {
  const passo = s.periodicidade === "diaria" ? DIA : s.periodicidade === "semanal" ? 7 * DIA : 30 * DIA;
  const fimAtual = Date.parse(s.fim);
  const numeroInicial = s.parcelas.filter((p) => p[0] === "parcela").length;
  return {
    fim: iso(fimAtual + periodos * passo),
    parcelas: Array.from({ length: periodos }, (_, i) => ({ numero: numeroInicial + i + 1, vencimento: dia(fimAtual + i * passo), valor_centavos: s.corpo.periodoCentavos })),
  };
}

function simularCancelamento(s: Semente, data?: string | null): SimulacaoDoCancelamento {
  const diaPedido = data ?? dia(Date.parse(AGORA_DO_SEED));
  if (diaPedido < dia(Date.parse(AGORA_DO_SEED))) throw new ErroApi(400, "validacao", "A data não pode ser antes de hoje", undefined, { data: "A data não pode ser antes de hoje" });
  if (s.status === "encerrada" || s.status === "cancelada") throw new ErroApi(409, "transicao_locacao", "Esta locação já foi encerrada");
  if (s.status === "aguardando_retirada") {
    const pago = s.parcelas.filter((p) => p[3] === "paga").reduce((a, p) => a + p[2], 0);
    return { antes_da_retirada: true, periodo_atual: null, dias_restantes: 0, valor_restante_centavos: 0, multa_centavos: 0, credito_semanas: { semanas: 0, valor_centavos: 0 }, credito_dias: { dias: 0, valor_centavos: 0 }, parcelas_canceladas_centavos: 0, devolver_centavos: pago, cobrar_centavos: 0, avisos: [] };
  }
  if (s.id === 2812) {
    return { antes_da_retirada: false, periodo_atual: { inicio: "2026-09-15", fim: "2026-10-15", dias: 30 }, dias_restantes: 8, valor_restante_centavos: 42400, multa_centavos: 8480, credito_semanas: { semanas: 1, valor_centavos: 37100 }, credito_dias: { dias: 0, valor_centavos: 0 }, parcelas_canceladas_centavos: 0, devolver_centavos: 28620, cobrar_centavos: 0, avisos: [] };
  }
  const restantes = Math.max(0, Math.ceil((Date.parse(`${dia(Date.parse(s.fim))}T12:00:00Z`) - Date.parse(`${diaPedido}T12:00:00Z`)) / DIA));
  if (restantes === 0) throw new ErroApi(409, "sem_dias_restantes", "Não sobra nenhum dia até o fim previsto. Registre a devolução.");
  const diasDoPeriodo = s.periodicidade === "semanal" ? 7 : s.periodicidade === "mensal" ? 30 : 1;
  const restante = Math.round((s.corpo.periodoCentavos / diasDoPeriodo) * Math.min(restantes, diasDoPeriodo));
  const multa = s.periodicidade === "diaria" ? 0 : Math.max(Math.round(restante * 0.2), s.corpo.diariaCentavos);
  return {
    antes_da_retirada: false,
    periodo_atual: null,
    dias_restantes: restantes,
    valor_restante_centavos: restante,
    multa_centavos: multa,
    credito_semanas: { semanas: 0, valor_centavos: 0 },
    credito_dias: { dias: 0, valor_centavos: 0 },
    parcelas_canceladas_centavos: 0,
    devolver_centavos: 0,
    cobrar_centavos: multa,
    avisos: s.periodicidade === "diaria" ? [{ codigo: "LOC-12", mensagem: "O acerto final usa a hora da devolução." }] : [],
  };
}

function abaDe(s: Semente, aba: AbaLocacoes): boolean {
  const r = resumo(s);
  switch (aba) {
    case "abertas": return ["aguardando_retirada", "ativa", "devolucao_atrasada"].includes(s.status);
    case "precisam_acao": return r.status === "devolucao_atrasada" || r.sinais.pagamento_atrasado || r.sinais.cancelamento_pendente || r.situacao.codigo === "aguardando_assinatura";
    case "devolvem_hoje": return r.sinais.devolve_hoje;
    case "encerradas": return s.status === "encerrada";
    case "canceladas": return s.status === "cancelada";
    case "rascunhos": return s.status === "rascunho";
  }
}

const normalizar = (t: string) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/-/g, "");

// ---- Nova locação ---------------------------------------------------------------------------------------------------

const EXTRAS: ExtraDeLocacao[] = [
  { id: 1, nome: "Capacete extra", valor_centavos: 300, cobranca: "por_periodo", ativo: true },
  { id: 2, nome: "Baú traseiro", valor_centavos: 200, cobranca: "por_periodo", ativo: true },
  { id: 3, nome: "Proteção contra roubo e furto", valor_centavos: 600, cobranca: "por_periodo", ativo: true },
  { id: 4, nome: "Condutor adicional", valor_centavos: 400, cobranca: "unica", ativo: true },
];

type PlanoEspecial = { id: number; nome: string; periodicidade: Periodicidade; regra: "preco_fixo" | "desconto_a_partir"; preco_centavos: number | null; desconto_pct: string | null; a_partir_do_periodo: number | null; categorias: never[]; condicoes: string; locacoes_ativas: number; ativo: boolean };
const PLANOS: PlanoEspecial[] = [
  { id: 1, nome: "Entregador", periodicidade: "semanal", regra: "preco_fixo", preco_centavos: 27900, desconto_pct: null, a_partir_do_periodo: null, categorias: [], condicoes: "Semanal com km livre e troca de óleo inclusa", locacoes_ativas: 18, ativo: true },
  { id: 2, nome: "Mensal fidelidade", periodicidade: "mensal", regra: "desconto_a_partir", preco_centavos: null, desconto_pct: "10.00", a_partir_do_periodo: 3, categorias: [], condicoes: "10% a partir do 3º mês seguido", locacoes_ativas: 4, ativo: true },
];

let proximoId = 2860;
let contagemDeLinks = 0;

/** Soma `n` períodos a um instante, mantendo a hora (America/Sao_Paulo não tem horário de verão desde 2019). */
function somarPeriodos(inicio: string, p: Periodicidade, n: number): string {
  const d = new Date(inicio);
  if (p === "mensal") d.setUTCMonth(d.getUTCMonth() + n);
  else d.setTime(d.getTime() + n * (p === "semanal" ? 7 : 1) * DIA);
  return d.toISOString();
}

function dividirEmParcelas(valor: number, n: number): number[] {
  const base = Math.floor(valor / n);
  return Array.from({ length: n }, (_, i) => (i === n - 1 ? valor - base * (n - 1) : base));
}

const reais = (centavos: number) => `R$ ${(centavos / 100).toFixed(2).replace(".", ",").replace(/\B(?=(\d{3})+(?!\d))/g, ".")}`;

/** O plano ligado do veículo escolhido (T-497); de outro veículo ou desligado, a API recusa (400 / 409 VEI-15). */
function planoDoVeiculoDe(e: EntradaDaLocacao) {
  if (!e.plano_veiculo_id) return undefined;
  const p = PLANOS_DA_TABELA.find((x) => x.id === e.plano_veiculo_id);
  if (!p) throw new ErroApi(400, "validacao", "Confira os campos destacados", undefined, { plano_veiculo_id: "Escolha um plano deste veículo." });
  if (!p.ligado) throw new ErroApi(409, "VEI-15", "A tabela de preços desta moto não está preenchida. Preencha para alugar.");
  return p;
}

/** O que a API faz em POST /api/locacoes/simular/ (calculo.py): preços da categoria, plano especial, extras, desconto e parcelas. */
async function simular(e: EntradaDaLocacao): Promise<SimulacaoDaLocacao> {
  if (e.tipo === "intencao_compra") return simularCompra(e);
  exigirCria();
  const [cliente, veiculo] = await Promise.all([clientesFalso.interno(e.cliente_id), veiculosFalso.obter(e.veiculo_id)]);
  const campos: Record<string, string> = {};
  // T-497 (ADR 0041): o plano do veículo dá o período, o parcelamento do mês, o valor e a caução; sem ele, vale o caminho antigo.
  const pl = planoDoVeiculoDe(e);
  const per: Periodicidade = pl ? (pl.periodo === "dia" ? "diaria" : pl.periodo === "mes" ? "mensal" : "semanal") : (e.periodicidade ?? "semanal");
  const parcel = pl ? (pl.como_paga === "mes_quatro_semanais" ? "quatro_semanais" : "a_vista") : e.parcelamento_mensal;
  const forma = e.forma_pagamento === "pix_automatico" ? "pix" : e.forma_pagamento;
  if (pl && !pl.formas_aceitas.includes(forma)) campos.forma_pagamento = `Este plano não aceita ${{ pix: "Pix", boleto: "Boleto", cartao: "Cartão", dinheiro: "Dinheiro" }[forma]}.`;
  const plano = e.plano_especial_id ? PLANOS.find((p) => p.id === e.plano_especial_id) : undefined;
  if (e.plano_especial_id) campos.plano_especial_id = "A Nova locação usa os planos do veículo. O plano especial não vale mais.";
  else if (e.plano_especial_id && (!plano || plano.periodicidade !== per)) campos.plano_especial_id = "Este plano não vale para a modalidade escolhida";
  const passo = per === "diaria" ? DIA : per === "semanal" ? 7 * DIA : 30 * DIA;
  const decorrido = e.fim_previsto ? Date.parse(e.fim_previsto) - Date.parse(e.inicio) : 0;
  const periodos = e.periodos || (e.fim_previsto ? Math.ceil(decorrido / passo) : 0);
  if (per === "mensal" && e.fim_previsto && decorrido < 28 * DIA) campos.fim_previsto = "A locação mensal tem 1 mês ou mais";
  else if (!Number.isInteger(periodos) || periodos < 1) campos.periodos = "Informe 1 período ou mais";
  if (!/^\d{1,3}(\.\d{1,2})?$/.test(e.desconto_pct) || Number(e.desconto_pct) > 100) campos.desconto_pct = "Informe um percentual de 0 a 100";
  if (Object.keys(campos).length > 0) throw new ErroApi(400, "validacao", "Confira os campos destacados", undefined, campos);

  const pv = tabelaDoVeiculoFalso(veiculo.id);
  const precoDe = (k: number) => {
    if (plano?.regra === "preco_fixo" && plano.preco_centavos) return plano.preco_centavos;
    const tabela = pl ? pl.valor_centavos : per === "diaria" ? pv.diaria_centavos : per === "semanal" ? pv.semanal_centavos : pv.mensal_centavos;
    return plano?.regra === "desconto_a_partir" && plano.a_partir_do_periodo && plano.desconto_pct && k >= plano.a_partir_do_periodo ? Math.round(tabela * (1 - Number(plano.desconto_pct) / 100)) : tabela;
  };
  const escolhidos = (e.extras ?? []).flatMap((x) => {
    const extra = EXTRAS.find((y) => y.id === x.extra_id);
    return extra ? [{ extra, quantidade: x.quantidade }] : [];
  });
  const porPeriodo = escolhidos.filter((x) => x.extra.cobranca === "por_periodo").reduce((a, x) => a + x.extra.valor_centavos * x.quantidade, 0);
  const unicos = escolhidos.filter((x) => x.extra.cobranca !== "por_periodo").reduce((a, x) => a + x.extra.valor_centavos * x.quantidade, 0);
  const pct = Number(e.desconto_pct);
  const precos = Array.from({ length: periodos }, (_, i) => precoDe(i + 1));
  const descontos = precos.map((p) => Math.round((p * pct) / 100));
  const valores = precos.map((p, i) => p - (descontos[i] ?? 0) + porPeriodo);
  valores[0] = (valores[0] ?? 0) + unicos;
  const primeiro = `${e.inicio.slice(0, 10)}T12:00:00Z`;
  const quatro = per === "mensal" && parcel === "quatro_semanais";
  const parcelas: ParcelaPrevista[] =
    per === "diaria"
      ? [{ numero: 1, vencimento: dia(Date.parse(primeiro)), valor_centavos: valores.reduce((a, v) => a + v, 0) }]
      : quatro
        ? valores.flatMap((v, k) => dividirEmParcelas(v, 4).map((parte, s) => ({ numero: k * 4 + s + 1, vencimento: dia(Date.parse(somarPeriodos(primeiro, "mensal", k)) + s * 7 * DIA), valor_centavos: parte })))
        : valores.map((v, k) => ({ numero: k + 1, vencimento: dia(Date.parse(somarPeriodos(primeiro, per, k))), valor_centavos: v }));
  const caucao = pl?.caucao_centavos ?? pv.caucao_centavos;
  const unidade = { diaria: ["diária", "diárias"], semanal: ["semana", "semanas"], quinzenal: ["quinzena", "quinzenas"], mensal: ["mês", "meses"] }[per];
  const proximos = parcelas[1]?.valor_centavos ?? precoDe(2) - Math.round((precoDe(2) * pct) / 100) + porPeriodo;
  const impedimentos: AvisoLocacao[] = [];
  const avisos: AvisoLocacao[] = [];
  if (cliente.status === "bloqueado") impedimentos.push({ codigo: "CLI-05", mensagem: "Cliente bloqueado por atraso. Quite o que deve antes de alugar." });
  if (cliente.status === "inativo") impedimentos.push({ codigo: "cliente_inativo", mensagem: "Cliente inativo. Reative o cadastro para alugar." });
  // T-410: o reservado também não passa; a confirmação reserva o veículo com qualquer início.
  if (veiculo.status !== "disponivel") impedimentos.push({ codigo: "LOC-03", mensagem: "Veículo indisponível no período" });
  // LOC-12: início com mais de 3 dias já passou do prazo de retirada (a API decide; o falso só imita).
  if (Date.parse(e.inicio) + 4 * DIA <= Date.parse(AGORA_DO_SEED)) impedimentos.push({ codigo: "inicio_vencido", mensagem: "O início já passou do prazo de retirada. Escolha uma data de início a partir de hoje." });
  if (cliente.status === "incompleto") avisos.push({ codigo: "CLI-03", mensagem: "Cadastro incompleto. Envie os documentos antes da retirada." });
  return {
    fim_previsto: somarPeriodos(e.inicio, per, periodos),
    periodos,
    linhas: [
      { rotulo: `${periodos} ${periodos === 1 ? unidade[0] : unidade[1]}${new Set(precos).size === 1 ? ` × ${reais(precos[0] ?? 0)}` : ""}`, valor_centavos: precos.reduce((a, p) => a + p, 0) },
      { rotulo: "Adicionais", valor_centavos: porPeriodo * periodos + unicos },
      { rotulo: "Desconto", valor_centavos: descontos.reduce((a, d) => a + d, 0) },
      { rotulo: "Caução (devolvida no fim)", valor_centavos: caucao },
    ],
    valor_periodo_centavos: (precos[0] ?? 0) - (descontos[0] ?? 0),
    proximos_periodos_centavos: proximos,
    hoje_na_retirada_centavos: (parcelas[0]?.valor_centavos ?? 0) + caucao,
    texto_retirada: `${per === "diaria" ? "Hoje: todas as diárias" : per === "semanal" ? "Hoje: primeira semana" : quatro ? "Hoje: primeira parcela do mês" : "Hoje: primeiro mês"} mais caução.`,
    parcelas_previstas: parcelas,
    caucoes_previstas: caucao ? [{ numero: 1, vencimento: parcelas[0]?.vencimento ?? e.inicio.slice(0, 10), valor_centavos: caucao }] : [],
    plano: pl ? { id: pl.id ?? 0, tipo: pl.tipo, rotulo: pl.rotulo, periodo: pl.periodo ?? "semana", como_paga: pl.como_paga ?? "tudo_na_retirada", formas_aceitas: pl.formas_aceitas, caucao_parcelas: pl.caucao_parcelas, franquia_km: pl.franquia_km, prazo_minimo_periodos: pl.prazo_minimo_periodos, multa_minima_centavos: pv.diaria_centavos, desconto_sem_aprovacao_pct: "5.00" } : null,
    caucao_centavos: caucao,
    diaria_centavos: pv.diaria_centavos,
    compra: null, // LOC-16: só na locação com intenção de compra
    precisa_aprovacao_desconto: pct > 5 && perfilAtualFalso() === "vendedor",
    impedimentos,
    avisos,
  };
}

/** LOC-16: simulação do plano de compra. O prazo, as parcelas e a última (com a caução abatida) vêm do plano; sem desconto nem extras (CA-420-02). */
/** VEI-16 (ADR 0041): a compra usa o plano do próprio veículo; o falso o tira da tabela da categoria, e o `plano_compra_id` é ignorado. */
const planoDeCompraDe = (_e: EntradaDaLocacao, categoria: number) => PLANOS_COMPRA.find((p) => p.categoria.id === categoria && p.ativo) ?? PLANOS_COMPRA.find((p) => p.ativo);

async function simularCompra(e: EntradaDaLocacao): Promise<SimulacaoDaLocacao> {
  exigirCria();
  const [cliente, veiculo] = await Promise.all([clientesFalso.interno(e.cliente_id), veiculosFalso.obter(e.veiculo_id)]);
  const campos: Record<string, string> = {};
  const plano = planoDeCompraDe(e, tabelaDoVeiculoFalso(veiculo.id).categoriaId);
  if (!plano || !plano.ativo) campos.plano_compra_id = "Este veículo não tem locação com compra ligada.";
  if ((e.extras ?? []).length > 0) campos.extras = "A locação com intenção de compra usa o valor do plano.";
  if (Number(e.desconto_pct) !== 0) campos.desconto_pct = "A locação com intenção de compra usa o valor do plano.";
  if (Object.keys(campos).length > 0 || !plano) throw new ErroApi(400, "validacao", "Confira os campos destacados", undefined, campos);
  const impedimentos: AvisoLocacao[] = [];
  if (cliente.status === "bloqueado") impedimentos.push({ codigo: "CLI-05", mensagem: "Cliente bloqueado por atraso. Quite o que deve antes de alugar." });
  if (veiculo.status !== "disponivel") impedimentos.push({ codigo: "LOC-03", mensagem: "Veículo indisponível no período" });
  const avisos: AvisoLocacao[] = [];
  if (!modeloDeCompra.publicado) avisos.push({ codigo: "LOC-16", mensagem: "Publique o modelo de contrato da locação com intenção de compra antes de confirmar.", link: "/admin/contratos" });
  const primeiro = `${e.inicio.slice(0, 10)}T12:00:00Z`;
  const parcelas: ParcelaPrevista[] = Array.from({ length: plano.parcelas }, (_, k) => ({
    numero: k + 1,
    vencimento: dia(Date.parse(somarPeriodos(primeiro, plano.periodicidade, k))),
    valor_centavos: k === plano.parcelas - 1 ? plano.ultima_parcela_centavos : plano.valor_parcela_centavos,
  }));
  return {
    fim_previsto: somarPeriodos(e.inicio, plano.periodicidade, plano.parcelas),
    periodos: plano.parcelas,
    linhas: [
      { rotulo: `${plano.parcelas} parcelas ${plano.periodicidade === "mensal" ? "mensais" : "semanais"} × ${reais(plano.valor_parcela_centavos)}`, valor_centavos: plano.valor_parcela_centavos * plano.parcelas },
      { rotulo: "Caução (abatida na última parcela)", valor_centavos: plano.caucao_centavos },
      { rotulo: "Última parcela", valor_centavos: plano.ultima_parcela_centavos },
    ],
    valor_periodo_centavos: plano.valor_parcela_centavos,
    proximos_periodos_centavos: plano.valor_parcela_centavos,
    hoje_na_retirada_centavos: plano.valor_parcela_centavos + plano.caucao_centavos,
    texto_retirada: "Na retirada: primeira parcela mais caução.",
    parcelas_previstas: parcelas,
    caucoes_previstas: [{ numero: 1, vencimento: parcelas[0]?.vencimento ?? e.inicio.slice(0, 10), valor_centavos: plano.caucao_centavos }],
    plano: null,
    caucao_centavos: plano.caucao_centavos,
    diaria_centavos: 0,
    precisa_aprovacao_desconto: false,
    impedimentos,
    avisos,
    compra: { periodicidade: plano.periodicidade, parcelas_total: plano.parcelas, valor_parcela_centavos: plano.valor_parcela_centavos, parcela_moto_centavos: plano.valor_parcela_centavos, adicional_centavos: 0, entrada_centavos: 0, ultima_parcela_centavos: plano.ultima_parcela_centavos, sobra_caucao_centavos: 0 },
  };
}

async function semente(id: number, e: EntradaDaLocacao, status: StatusLocacao, anterior?: Semente): Promise<Semente> {
  const [sim, cliente, veiculo] = await Promise.all([simular(e), clientesFalso.interno(e.cliente_id), veiculosFalso.obter(e.veiculo_id)]);
  const confirmada = status !== "rascunho";
  return {
    id,
    status,
    cliente: { id: cliente.id, nome: cliente.nome },
    veiculo: { id: veiculo.id, modelo: `${veiculo.marca} ${veiculo.modelo}`, placa: veiculo.placa, tipo: veiculo.tipo_veiculo },
    periodicidade: sim.plano ? (sim.plano.periodo === "dia" ? "diaria" : sim.plano.periodo === "mes" ? "mensal" : "semanal") : (e.periodicidade ?? "semanal"),
    inicio: e.inicio,
    fim: sim.fim_previsto ?? e.inicio,
    situacao: confirmada ? { codigo: "aguardando_assinatura", rotulo: "Aguardando assinatura", tom: "neutro" } : { codigo: "rascunho", rotulo: "Rascunho", tom: "neutro" },
    pagamento: { rotulo: confirmada ? `${reais(sim.hoje_na_retirada_centavos)} a receber` : "—", tom: "neutro", em_aberto_centavos: confirmada ? sim.hoje_na_retirada_centavos : 0 },
    acao: { codigo: "abrir", rotulo: "Abrir" },
    corpo: { periodoCentavos: sim.valor_periodo_centavos, diariaCentavos: sim.diaria_centavos, caucaoCentavos: sim.caucao_centavos, kmSaida: null, contrato: null },
    parcelas: confirmada ? [...sim.parcelas_previstas.map((p): Semente["parcelas"][number] => ["parcela", p.vencimento, p.valor_centavos, "aberta"]), ["caucao", e.inicio.slice(0, 10), sim.caucao_centavos, "aberta"]] : [],
    extras: (e.extras ?? []).flatMap((x) => EXTRAS.find((y) => y.id === x.extra_id)?.nome ?? []),
    desconto: e.desconto_pct,
    eventos: anterior?.eventos ?? [[AGORA_DO_SEED, "Locação criada", ""]],
    entrada: e,
    ...(e.tipo === "intencao_compra" && sim.compra
      ? { compra: { plano: { id: planoDeCompraDe(e, tabelaDoVeiculoFalso(veiculo.id).categoriaId)?.id ?? 0, nome: planoDeCompraDe(e, tabelaDoVeiculoFalso(veiculo.id).categoriaId)?.nome ?? "" }, total: sim.compra.parcelas_total, valorCentavos: sim.compra.valor_parcela_centavos, ultimaCentavos: sim.compra.ultima_parcela_centavos } }
      : {}),
  };
}

export const locacoesFalso = {
  async tipos(): Promise<TiposDaNovaLocacao> {
    await pausa(100);
    // T-543: a Nova locação só tem a comum, com a chave ligada ou desligada.
    return { compra_ligada: true, tipos: [{ valor: "comum", rotulo: "Comum" }] };
  },

  async extras(): Promise<{ resultados: ExtraDeLocacao[] }> {
    await pausa(100);
    return { resultados: EXTRAS.filter((x) => x.ativo) };
  },

  async simular(e: EntradaDaLocacao): Promise<SimulacaoDaLocacao> {
    await pausa(150);
    return simular(e);
  },

  /** 201 com o rascunho e o código já reservado. */
  async criar(e: EntradaDaLocacao): Promise<LocacaoCompleta> {
    await pausa(250);
    const s = await semente(proximoId++, e, "rascunho");
    SEMENTES.push(s);
    return detalhe(s);
  },

  /** O PATCH só vale em rascunho (409 `transicao_locacao` nos outros estados). */
  async atualizar(id: number, e: EntradaDaLocacao): Promise<LocacaoCompleta> {
    await pausa(250);
    const antigo = achar(id);
    if (antigo.status !== "rascunho") throw new ErroApi(409, "transicao_locacao", "Só é possível editar uma locação em rascunho");
    const novo = await semente(id, e, "rascunho", antigo);
    SEMENTES[SEMENTES.indexOf(antigo)] = novo;
    return detalhe(novo);
  },

  /** Congela os preços e cria as contas. Recusa os impedimentos da simulação (409 `LOC-03`, 422 `CLI-05`, `cliente_inativo`). */
  async confirmar(id: number, corpo: { primeiro_vencimento?: string | null } = {}): Promise<LocacaoCompleta> {
    await pausa(300);
    exigirCria();
    const antigo = achar(id);
    if (antigo.status !== "rascunho" || !antigo.entrada) throw new ErroApi(409, "transicao_locacao", "Só é possível confirmar uma locação em rascunho");
    if (antigo.entrada.tipo === "intencao_compra" && !modeloDeCompra.publicado)
      throw new ErroApi(422, "LOC-16", "Publique o modelo de contrato da locação com intenção de compra antes de confirmar.", { link: "/admin/contratos" });
    const bloqueio = (await simular(antigo.entrada)).impedimentos[0];
    if (bloqueio?.codigo === "inicio_vencido") throw new ErroApi(409, "inicio_vencido", bloqueio.mensagem, { inicio: dia(Date.parse(antigo.entrada.inicio)), ultimo_dia_retirada: dia(Date.parse(antigo.entrada.inicio) + 3 * DIA) });
    if (bloqueio) throw new ErroApi(bloqueio.codigo === "LOC-03" ? 409 : 422, bloqueio.codigo, bloqueio.mensagem);
    const novo = await semente(id, antigo.entrada, "aguardando_retirada", antigo);
    const primeira = novo.parcelas.find((p) => p[0] === "parcela");
    if (corpo.primeiro_vencimento && primeira) primeira[1] = corpo.primeiro_vencimento;
    novo.eventos = [...novo.eventos, [AGORA_DO_SEED, "Locação confirmada", "aguardando a vistoria de saída"]];
    SEMENTES[SEMENTES.indexOf(antigo)] = novo;
    return detalhe(novo);
  },

  async listar(f: FiltroLocacoes = {}): Promise<ListaLocacoes> {
    await pausa(200);
    if (perfilAtualFalso() === "vistoriador") throw new ErroApi(403, "sem_permissao", "Você não tem permissão para ver as locações");
    const aba = f.aba ?? "abertas";
    let lista = SEMENTES.filter((s) => abaDe(s, aba));
    if (f.periodicidade) lista = lista.filter((s) => s.periodicidade === f.periodicidade);
    if (f.veiculo) lista = lista.filter((s) => s.veiculo.id === f.veiculo);
    if (f.cliente) lista = lista.filter((s) => s.cliente.id === f.cliente);
    if (f.busca) {
      const b = normalizar(f.busca);
      lista = lista.filter((s) => normalizar(`${s.cliente.nome}LOC${s.id}${s.veiculo.placa}`).includes(b));
    }
    lista = [...lista].sort((a, b) => (f.ordem === "-inicio" ? b.inicio.localeCompare(a.inicio) : 0));
    const inicio = Number(f.cursor ?? 0);
    const conta = (a: AbaLocacoes) => SEMENTES.filter((s) => abaDe(s, a)).length;
    // Os totais da carteira inteira (42 ativas, 310 encerradas) vêm da API; as demais contagens saem das linhas de exemplo.
    return {
      indicadores: {
        ativas: 42,
        frota_alugada_pct: "71.00",
        devolvem_hoje: conta("devolvem_hoje"),
        devolvem_hoje_ate_12h: 0,
        devolucao_atrasada: 1,
        devolucao_atrasada_destaque: "Rafael · 25 dias",
        pagamentos_atrasados: 2,
        pagamentos_atrasados_centavos: 164640,
      },
      contagens: { abertas: 42, precisam_acao: conta("precisam_acao"), devolvem_hoje: conta("devolvem_hoje"), encerradas: 310, canceladas: 12, rascunhos: 0 },
      resultados: lista.slice(inicio, inicio + TAMANHO).map(resumo),
      proximo: inicio + TAMANHO < lista.length ? String(inicio + TAMANHO) : null,
      anterior: inicio > 0 ? String(Math.max(inicio - TAMANHO, 0)) : null,
    };
  },

  async obter(id: number): Promise<LocacaoCompleta> {
    await pausa(150);
    const s = achar(id);
    // Algumas locações da semente têm cliente que o falso de clientes não conhece: ficam sem contato.
    const cliente = await clientesFalso.interno(s.cliente.id).catch(() => null);
    const d = detalhe(s);
    return { ...d, cliente: { ...d.cliente, celular: cliente?.celular ?? null, cnh_categoria: cliente?.cnh?.categoria ?? null } };
  },

  async historico(id: number): Promise<HistoricoDaLocacao> {
    await pausa(150);
    const s = achar(id);
    const vistoriador = perfilAtualFalso() === "vistoriador";
    return {
      resultados: s.eventos
        .filter(([, rotulo]) => !(vistoriador && /pagamento/i.test(rotulo)))
        .map(([em, rotulo, detalhe]) => ({ em, rotulo, detalhe, tipo: /vistoria/i.test(rotulo) ? "vistoria" : /pagamento/i.test(rotulo) ? "pagamento" : "locacao" })),
    };
  },

  async simularRenovacao(id: number, corpo: { periodos?: number | null; fim_previsto?: string | null }): Promise<SimulacaoDaRenovacao> {
    await pausa(200);
    exigirCria();
    const s = achar(id);
    if (s.compra) throw new ErroApi(409, "LOC-16", "A locação com intenção de compra não se renova.");
    if (!ativa(s)) throw new ErroApi(409, "transicao_locacao", "Só é possível renovar uma locação ativa");
    if (s.cancelamento) throw new ErroApi(409, "cancelamento_em_andamento", "Há um cancelamento em andamento nesta locação");
    const periodos = corpo.periodos ?? 0;
    if (!Number.isInteger(periodos) || periodos < 1) throw new ErroApi(400, "validacao", "Confira os campos destacados", undefined, { periodos: "Informe 1 período ou mais" });
    const { fim, parcelas: novas } = parcelasDe(s, periodos);
    return { fim_previsto_atual: s.fim, fim_previsto: fim, periodos, valor_periodo_centavos: s.corpo.periodoCentavos, parcelas_novas: novas, total_centavos: novas.reduce((a, p) => a + p.valor_centavos, 0) };
  },

  async renovar(id: number, corpo: { periodos?: number | null; fim_previsto?: string | null }): Promise<LocacaoCompleta> {
    const sim = await this.simularRenovacao(id, corpo);
    const s = achar(id);
    s.fim = sim.fim_previsto ?? s.fim;
    for (const p of sim.parcelas_novas) s.parcelas.splice(s.parcelas.findIndex((x) => x[0] === "caucao"), 0, ["parcela", p.vencimento, p.valor_centavos, "aberta"]);
    s.eventos.push([AGORA_DO_SEED, "Renovação", `${sim.periodos} ${sim.periodos === 1 ? ROTULO_PERIODICIDADE[s.periodicidade] : "períodos"} a mais`]);
    return detalhe(s);
  },

  async simularCancelamento(id: number, corpo: { data?: string | null } = {}): Promise<SimulacaoDoCancelamento> {
    await pausa(200);
    return simularCancelamento(achar(id), corpo.data);
  },

  /** 200 com a locação quando vale na hora; 202 com o pedido quando quem pede é o vendedor. */
  async cancelar(id: number, corpo: { motivo: string; data?: string | null; forma_devolucao: FormaDevolucaoCancelamento }): Promise<{ status: 200; locacao: LocacaoCompleta } | { status: 202; pedido: PedidoDeCancelamento }> {
    await pausa(300);
    const s = achar(id);
    if (s.trocaPendente) throw new ErroApi(409, "troca_pendente", "Conclua ou cancele a troca antes");
    const acoes = acoesDe(s, perfilAtualFalso());
    if (!acoes.cancelar) throw new ErroApi(s.cancelamento ? 409 : 403, s.cancelamento ? "cancelamento_em_andamento" : "sem_permissao", s.cancelamento ? "Já existe um pedido de cancelamento para esta locação" : "Você não tem permissão para cancelar");
    if (!corpo.motivo.trim()) throw new ErroApi(400, "validacao", "Confira os campos destacados", undefined, { motivo: "Informe o motivo" });
    const sim = simularCancelamento(s, corpo.data);
    const base = { data: corpo.data ?? dia(Date.parse(AGORA_DO_SEED)), multa: sim.multa_centavos, credito: sim.credito_semanas.valor_centavos, devolver: sim.devolver_centavos, motivo: corpo.motivo };
    if (acoes.cancelar === "pedir") {
      s.cancelamento = { status: "pendente", ...base };
      s.sinais = { ...s.sinais, cancelamento_pendente: true };
      s.situacao = { codigo: "cancelamento_pendente", rotulo: "Pedido de cancelamento", tom: "alerta" };
      s.pagamento = { rotulo: `Multa R$ ${(sim.multa_centavos / 100).toFixed(2).replace(".", ",")}`, tom: "neutro", em_aberto_centavos: 0 };
      s.eventos.push([AGORA_DO_SEED, "Pedido de cancelamento", "aguardando o gerente"]);
      return { status: 202, pedido: { id: 88, tipo: "APR-02", status: "pendente" } as PedidoDeCancelamento };
    }
    if (sim.antes_da_retirada) {
      s.status = "cancelada";
      s.situacao = { codigo: "cancelada", rotulo: "Cancelada", tom: "neutro" };
    } else {
      s.cancelamento = { status: "aprovado", ...base };
      s.situacao = { codigo: "cancelamento_aprovado", rotulo: "Encerramento aprovado", tom: "info" };
    }
    s.eventos.push([AGORA_DO_SEED, sim.antes_da_retirada ? "Locação cancelada" : "Encerramento antecipado aprovado", corpo.motivo]);
    return { status: 200, locacao: detalhe(s) };
  },

  /** LOC-16: encerra por atraso a locação com parcela atrasada, com a data de hoje; sem multa nem crédito. */
  async encerrarPorAtraso(id: number, corpo: { motivo: string; data?: string | null }): Promise<LocacaoCompleta> {
    await pausa(300);
    const perfil = perfilAtualFalso();
    if (perfil !== "administrador" && perfil !== "gerente") throw new ErroApi(403, "sem_permissao", "Você não tem permissão para esta ação");
    const s = achar(id);
    if (!s.compra || !s.sinais?.pagamento_atrasado) throw new ErroApi(409, "LOC-16", "Esta locação não tem parcela atrasada. Para encerrar a pedido do cliente, use Cancelar locação.");
    if (!corpo.motivo.trim()) throw new ErroApi(400, "validacao", "Confira os campos destacados", undefined, { motivo: "Informe o motivo" });
    const hoje = dia(Date.parse(AGORA_DO_SEED));
    if (corpo.data && corpo.data !== hoje) throw new ErroApi(400, "validacao", "Confira os campos destacados", undefined, { data: "Informe a data de hoje." });
    s.cancelamento = { status: "aprovado", data: hoje, multa: 0, credito: 0, devolver: 0, motivo: corpo.motivo, porAtraso: true };
    s.situacao = { codigo: "cancelamento_aprovado", rotulo: "Encerramento aprovado", tom: "info" };
    s.eventos.push([AGORA_DO_SEED, "Encerrada por atraso", corpo.motivo]);
    return detalhe(s);
  },

  /** VEN-11: a transferência no Detran da locação quitada. */
  async registrarTransferencia(id: number, corpo: { feita_em: string }): Promise<LocacaoCompleta> {
    await pausa(300);
    const perfil = perfilAtualFalso();
    if (perfil !== "administrador" && perfil !== "gerente") throw new ErroApi(403, "sem_permissao", "Você não tem permissão para esta ação");
    const s = achar(id);
    if (!s.compra?.vendaId) throw new ErroApi(404, "nao_encontrado", "Esta locação não tem venda da quitação.");
    if (s.compra.transferenciaEm) throw new ErroApi(409, "VEN-11", "A transferência desta venda já foi registrada.");
    if (!/^\d{4}-\d{2}-\d{2}$/.test(corpo.feita_em)) throw new ErroApi(400, "validacao", "Confira os campos destacados", undefined, { feita_em: "Informe a data." });
    s.compra.transferenciaEm = corpo.feita_em;
    s.eventos.push([AGORA_DO_SEED, `Transferência no Detran feita em ${corpo.feita_em.split("-").reverse().join("/")}`, "Rodrigo Pinheiro"]);
    return detalhe(s);
  },

  async trocarVeiculo(id: number, corpo: { veiculo_novo_id: number; motivo: string }): Promise<TrocaPedida> {
    await pausa(300);
    exigirCria();
    const s = achar(id);
    if (s.compra) throw new ErroApi(409, "LOC-16", "A locação com intenção de compra não troca de veículo. Encerre esta e abra outra.");
    if (s.status !== "ativa") throw new ErroApi(409, "transicao_locacao", "Só é possível trocar o veículo de uma locação ativa");
    if (s.trocaPendente) throw new ErroApi(409, "troca_pendente", "Já existe uma troca de veículo pendente nesta locação");
    if (!corpo.motivo.trim()) throw new ErroApi(400, "validacao", "Confira os campos destacados", undefined, { motivo: "Informe o motivo" });
    const novo = await veiculosFalso.obter(corpo.veiculo_novo_id);
    if (novo.status !== "disponivel") throw new ErroApi(422, "LOC-03", "Veículo indisponível no período");
    s.trocaPendente = true;
    s.troca = { id: s.id * 10, motivo: corpo.motivo, novo: { id: novo.id, modelo: novo.modelo, placa: novo.placa }, saidaConcluida: false };
    s.devolucaoId = s.id * 10;
    s.eventos.push([AGORA_DO_SEED, "Troca de veículo pedida", corpo.motivo]);
    return { troca: { id: s.id * 10, status: "pendente", devolucao_vistoria_id: s.id * 10 + 1, saida_vistoria_id: s.id * 10 + 2 } };
  },

  /** 200 com a troca cancelada. 409 `transicao_troca` sem troca pendente e `troca_saida_concluida` com o veículo novo já entregue (docs/api/locacoes.md). */
  async cancelarTroca(id: number, corpo: { motivo: string }): Promise<TrocaCancelada> {
    await pausa(300);
    exigirCria();
    const s = achar(id);
    if (!ativa(s)) throw new ErroApi(409, "transicao_locacao", "Só é possível cancelar a troca de uma locação ativa");
    if (!s.trocaPendente || !s.troca) throw new ErroApi(409, "transicao_troca", "Esta locação não tem troca de veículo pendente.");
    if (!corpo.motivo.trim()) throw new ErroApi(400, "validacao", "Confira os campos destacados", undefined, { motivo: "Informe o motivo do cancelamento da troca." });
    if (s.troca.saidaConcluida) throw new ErroApi(409, "troca_saida_concluida", "O veículo novo já foi entregue. Conclua a troca com a chegada do veículo antigo.");
    const trocaId = s.troca.id;
    s.trocaPendente = false;
    s.troca = undefined;
    s.devolucaoId = null;
    s.eventos.push([AGORA_DO_SEED, "Troca de veículo cancelada", corpo.motivo]);
    return { troca: { id: trocaId, status: "cancelada", cancelada_em: AGORA_DO_SEED, saida_vistoria: { id: trocaId + 2, status: "descartada" }, devolucao_vistoria: { id: trocaId + 1, status: "descartada" }, conta_caucao: null, devolucao_id: null } };
  },

  async gerarContrato(id: number): Promise<{ contrato_id: number; status: "enviado" }> {
    await pausa(250);
    const s = achar(id);
    const perfil = perfilAtualFalso();
    if (perfil !== "administrador" && perfil !== "gerente" && perfil !== "vendedor") throw new ErroApi(403, "sem_permissao", "Você não tem permissão para gerar o contrato");
    if (s.cancelamento) throw new ErroApi(409, "cancelamento_em_curso", "A locação tem um cancelamento em andamento.");
    if (s.corpo.contrato) throw new ErroApi(409, "contrato_existente", "Esta locação já tem contrato. Use reenviar para mandar de novo.");
    s.corpo.contrato = { status: "enviado", modelo: "Locação semanal", assinadoEm: null };
    s.eventos.push([AGORA_DO_SEED, "Contrato enviado por WhatsApp", "aguardando assinatura"]);
    return { contrato_id: s.id + 100, status: "enviado" };
  },

  /** LOC-17: o "Registrar retirada" (administrador e gerente), com motivo e a vistoria de saída feita. */
  async registrarRetirada(id: number, corpo: { motivo: string }): Promise<LocacaoCompleta> {
    await pausa(250);
    const s = achar(id);
    const perfil = perfilAtualFalso();
    if (perfil !== "administrador" && perfil !== "gerente") throw new ErroApi(403, "permissao", "Você não tem permissão para esta ação");
    if (!corpo.motivo.trim()) throw new ErroApi(400, "validacao", "Confira os campos destacados", undefined, { motivo: "Informe o motivo." });
    if (s.status !== "aguardando_retirada") throw new ErroApi(409, "transicao_locacao", "Esta locação não está aguardando retirada.");
    if (s.corpo.kmSaida === null) throw new ErroApi(409, "vistoria_saida_pendente", "Faça a vistoria de saída antes da retirada.");
    s.status = "ativa";
    s.retiradaAMao = true;
    // LOC-17 (PR #541): a situação diz o que falta; o código continua `pendencia_retirada`.
    const semAssinatura = s.corpo.contrato?.status !== "assinado";
    const semPagamento = s.parcelas.some((p) => (p[0] === "caucao" || p === s.parcelas.find((x) => x[0] === "parcela")) && p[3] !== "paga");
    const rotulo = semAssinatura && semPagamento ? "Faltam assinatura e pagamento" : semAssinatura ? "Falta a assinatura" : "Falta o 1º pagamento";
    s.situacao = { codigo: "pendencia_retirada", rotulo, tom: "alerta" };
    s.eventos.push([AGORA_DO_SEED, "Retirada", `Retirada registrada à mão. Motivo: ${corpo.motivo.trim()}`]);
    return detalhe(s);
  },

  async copiarLinkDoContrato(id: number): Promise<LinkDoContrato> {
    await pausa(250);
    const perfil = perfilAtualFalso();
    if (perfil !== "administrador" && perfil !== "gerente" && perfil !== "vendedor") throw new ErroApi(403, "sem_permissao", "Você não tem permissão para gerar o link do contrato");
    const s = achar(id);
    if (!s.corpo.contrato) throw new ErroApi(409, "sem_contrato", "Esta locação ainda não tem contrato");
    if (s.corpo.contrato.status === "assinado") throw new ErroApi(409, "contrato_assinado", "O contrato já foi assinado");
    s.eventos.push([AGORA_DO_SEED, "Copiou o link para assinar o contrato", "cópia"]);
    return { link: `https://motorapida.girolocadoras.com.br/assinar#fake-${id}-${++contagemDeLinks}`, expira_em: "2026-10-14T14:00:00Z", aviso: "O link anterior deixa de valer.", contrato: { id: s.id + 100, status: s.corpo.contrato.status } as unknown as LinkDoContrato["contrato"] };
  },

  async reenviarContrato(id: number): Promise<void> {
    await pausa(250);
    const s = achar(id);
    if (!s.corpo.contrato) throw new ErroApi(409, "sem_contrato", "Esta locação ainda não tem contrato");
    s.eventos.push([AGORA_DO_SEED, s.corpo.contrato.status === "assinado" ? "Contrato reenviado" : "Link de assinatura reenviado", "WhatsApp"]);
  },

  async pdfDoContrato(id: number): Promise<{ url: string; url_expira_em: string }> {
    await pausa(200);
    achar(id);
    return { url: `/contratos/LOC-${id}.pdf`, url_expira_em: iso(Date.parse(AGORA_DO_SEED) + 15 * 60_000) };
  },
};

// ---- Pontes para o falso de vistorias (as duas telas mexem na mesma locação) ----------------------------------------

export type DadosDaLocacaoParaVistoria = {
  id: number;
  codigo: string;
  status: StatusLocacao;
  cliente: { id: number; nome: string };
  veiculo: { id: number; modelo: string; placa: string };
  periodicidade: Periodicidade;
  inicio: string;
  fim: string;
  kmSaida: number | null;
  diariaCentavos: number;
  periodoCentavos: number;
  caucaoCentavos: number;
  caucaoPaga: boolean;
  extras: string[];
  cancelamentoAprovado: boolean;
  trocaPendente: boolean;
  diferencaTrocaCentavos: number;
  parcelasAbertas: { numero: number; total: number; vencimento: string; valorCentavos: number }[];
};

export function dadosDaLocacaoParaVistoria(id: number): DadosDaLocacaoParaVistoria {
  const s = achar(id);
  const parcelas = s.parcelas.filter((p) => p[0] === "parcela");
  return {
    id: s.id,
    codigo: `LOC-${s.id}`,
    status: s.status,
    cliente: s.cliente,
    veiculo: s.veiculo,
    periodicidade: s.periodicidade,
    inicio: s.inicio,
    fim: s.fim,
    kmSaida: s.corpo.kmSaida,
    diariaCentavos: s.corpo.diariaCentavos,
    periodoCentavos: s.corpo.periodoCentavos,
    caucaoCentavos: s.corpo.caucaoCentavos,
    caucaoPaga: s.parcelas.some((p) => p[0] === "caucao" && p[3] === "paga"),
    extras: s.extras ?? [],
    cancelamentoAprovado: s.cancelamento?.status === "aprovado",
    trocaPendente: !!s.trocaPendente,
    diferencaTrocaCentavos: s.diferencaTrocaCentavos ?? 0,
    parcelasAbertas: parcelas.flatMap((p, i) => (["aberta", "vence_hoje", "atrasada"].includes(p[3]) ? [{ numero: i + 1, total: parcelas.length, vencimento: p[1], valorCentavos: p[2] }] : [])),
  };
}

/** A vistoria de saída concluída grava o km e, com contrato assinado e 1º pagamento, ativa a locação (docs/api/locacoes.md). */
export function aplicarSaidaConcluida(id: number, km: number, em: string): void {
  const s = achar(id);
  s.corpo.kmSaida = km;
  s.eventos.push([em, "Vistoria de saída concluída", `${km.toLocaleString("pt-BR")} km`]);
  const assinado = s.corpo.contrato?.status === "assinado";
  const pago = s.parcelas.some((p) => p[0] === "parcela" && p[3] === "paga") && s.parcelas.filter((p) => p[0] === "caucao").every((p) => p[3] === "paga");
  if (assinado && pago) {
    s.status = "ativa";
    s.situacao = { codigo: "ativa", rotulo: "Ativa", tom: "sucesso" };
  } else if (!assinado) {
    s.situacao = { codigo: "aguardando_assinatura", rotulo: "Aguardando assinatura", tom: "neutro" };
  } else {
    s.situacao = { codigo: "aguardando_pagamento", rotulo: "Aguardando pagamento", tom: "neutro" };
  }
}

/** Encerrar a devolução leva a locação a `encerrada` (ou `cancelada` no encerramento antecipado aprovado). */
export function aplicarDevolucaoEncerrada(id: number, em: string, antecipado: boolean): void {
  const s = achar(id);
  s.status = antecipado ? "cancelada" : "encerrada";
  s.situacao = antecipado ? { codigo: "cancelada", rotulo: "Cancelada", tom: "neutro" } : { codigo: "encerrada", rotulo: "Encerrada", tom: "neutro" };
  s.pagamento = { rotulo: "Pago", tom: "sucesso", em_aberto_centavos: 0 };
  s.acao = { codigo: "abrir", rotulo: "Abrir" };
  s.sinais = {};
  s.eventos.push([em, "Devolução concluída", ""]);
}

/** A troca de veículo vai para as duas vistorias; o falso só marca que há troca pendente e guarda o id da devolução. */
export function vincularDevolucao(id: number, devolucaoId: number): void {
  achar(id).devolucaoId = devolucaoId;
}

/** Só para testes: a entrega do veículo novo (saída concluída) ou a diferença do período de uma troca concluída. */
export function simularTroca(id: number, estado: { saidaConcluida?: boolean; diferencaCentavos?: number }): void {
  const s = achar(id);
  if (estado.saidaConcluida !== undefined && s.troca) s.troca.saidaConcluida = estado.saidaConcluida;
  if (estado.diferencaCentavos !== undefined) s.diferencaTrocaCentavos = estado.diferencaCentavos;
}
