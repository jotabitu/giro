import type { CodigoAcaoLocacao, LocacaoResumo, ParcelaDaLocacao, Periodicidade, StatusParcela } from "@/lib/api";
import type { TomStatus } from "@/design-system";
import { agoraDaTela } from "@/lib/ambiente";
import { dataCompleta, dataCurta, diaDe, horaCurta } from "@/lib/formatos";
// T-524: as formas da baixa ("Cartão de débito"), as mesmas do Receber e do detalhe da conta.
import { rotuloDaForma } from "@/lib/financeiro";

/** Para onde a ação principal da linha leva (a API só diz qual é a ação). */
export function rotaDaAcaoLocacao(l: Pick<LocacaoResumo, "id" | "acao_principal">): string {
  const codigo: CodigoAcaoLocacao = l.acao_principal.codigo;
  if (codigo === "cobrar") return "/financeiro/receber";
  if (codigo === "receber_devolucao") return `/locacoes/${l.id}/devolucao`;
  return `/locacoes/${l.id}`;
}

/**
 * Coluna Pagamento da lista e da seção Locações do cliente (LOC-17, T-456): o texto e a caução vêm prontos da API, e a tela
 * não troca um pelo outro (a forma "Pix" com parcela por vencer não vira "Pago"). Aqui só se juntam os dois numa linha.
 */
export function textoDoPagamento(p: { rotulo: string } | null | undefined, caucao: { rotulo: string } | null | undefined): string {
  if (!p) return "—";
  return caucao ? `${p.rotulo} · ${caucao.rotulo}` : p.rotulo;
}

/** "05 set → 12 set". O dia de hoje sai "hoje"; a hora da devolução aparece quando a API diz que devolve hoje. */
export function periodoDaLocacao(l: Pick<LocacaoResumo, "inicio" | "fim_previsto" | "sinais">, agora: Date = agoraDaTela()): string {
  if (!l.inicio) return "—";
  const hoje = diaDe(agora.toISOString());
  const ini = diaDe(l.inicio) === hoje ? "hoje" : dataCurta(l.inicio);
  if (!l.fim_previsto) return ini;
  const fim = diaDe(l.fim_previsto) === hoje ? "hoje" : dataCurta(l.fim_previsto);
  return `${ini} → ${fim}${l.sinais.devolve_hoje ? ` ${horaCurta(l.fim_previsto)}` : ""}`;
}

/** "14 out às 18:00". */
export function dataEHora(iso: string): string {
  return `${dataCurta(iso)} às ${horaCurta(iso)}`;
}

/** "faltam 7 dias", "faltam 5 horas", "falta 1 hora", "faltam 20 minutos". Só formata o que a API mandou (`faltam_minutos`). */
export function textoFaltam(minutos: number): string {
  if (minutos <= 0) return "no prazo da devolução";
  const dias = Math.floor(minutos / 1440);
  if (dias >= 1) return `${dias === 1 ? "falta" : "faltam"} ${dias} ${dias === 1 ? "dia" : "dias"}`;
  const horas = Math.floor(minutos / 60);
  if (horas >= 1) return `${horas === 1 ? "falta" : "faltam"} ${horas} ${horas === 1 ? "hora" : "horas"}`;
  return `${minutos === 1 ? "falta" : "faltam"} ${minutos} ${minutos === 1 ? "minuto" : "minutos"}`;
}

const UNIDADE: Record<Periodicidade, [string, string]> = { diaria: ["diária", "diárias"], semanal: ["semana", "semanas"], quinzenal: ["quinzena", "quinzenas"], mensal: ["mês", "meses"] };

/** "2 semanas". */
export function textoDoPeriodo(periodos: number, periodicidade: Periodicidade): string {
  const [um, varios] = UNIDADE[periodicidade];
  return `${periodos} ${periodos === 1 ? um : varios}`;
}


const ROTULO_PARCELA: Record<StatusParcela, string> = {
  aberta: "Em aberto",
  vence_hoje: "Vence hoje",
  atrasada: "Atrasada",
  paga: "Pago",
  renegociada: "Renegociada",
  cancelada: "Cancelada",
  estornada: "Estornada",
};
const TOM_PARCELA: Record<StatusParcela, TomStatus> = { aberta: "neutro", vence_hoje: "alerta", atrasada: "critico", paga: "sucesso", renegociada: "atencao", cancelada: "neutro", estornada: "neutro" };

/**
 * Selo da parcela: "Pago · Pix", "Atrasada", a observação da caução paga ("Devolver na entrega") e, na compra (LOC-16),
 * a situação da parcela de R$ 0,00 ("paga com a caução") e o "caução abatida" da última parcela com valor. Os textos vêm da API.
 */
export function seloDaParcela(p: Pick<ParcelaDaLocacao, "tipo" | "status" | "forma" | "observacao"> & { paga_com_caucao?: boolean }): { texto: string; tom: TomStatus } {
  if (p.tipo === "caucao" && p.status === "paga" && p.observacao) return { texto: p.observacao, tom: "info" };
  // Não é conta: sem forma de pagamento, a situação é a observação da API.
  if (p.paga_com_caucao && p.observacao) return { texto: p.observacao, tom: TOM_PARCELA[p.status] };
  const base = ROTULO_PARCELA[p.status];
  const texto = p.status === "paga" && p.forma ? `${base} · ${rotuloDaForma(p.forma)}` : base;
  return { texto: p.tipo === "parcela" && p.observacao ? `${texto} · ${p.observacao}` : texto, tom: TOM_PARCELA[p.status] };
}

/** Chave da linha da ficha: a parcela paga com a caução não tem `id`. */
export const chaveDaParcela = (p: Pick<ParcelaDaLocacao, "id" | "tipo" | "numero">): string => `${p.tipo}-${p.numero ?? ""}-${p.id ?? ""}`;

/**
 * "1", "2" na coluna Parcela; nos outros tipos, o `rotulo` da API ("Caução", "Entrada", "Multa", T-524).
 * A última parcela de R$ 0,00 da compra leva o rótulo inteiro da API, "Parcela 104 de 104" (LOC-16, T-543 · 16).
 */
export function rotuloDaParcela(p: Pick<ParcelaDaLocacao, "tipo" | "numero" | "rotulo"> & { paga_com_caucao?: boolean }): string {
  if (p.paga_com_caucao) return p.rotulo;
  return p.tipo === "parcela" ? String(p.numero ?? "") : p.rotulo;
}

/** Vencimento na seção Pagamentos: "06 out"; na parcela paga com a caução, que cai anos depois, com o ano: "27/09/2028" (LOC-16, CA-543-45). */
export function vencimentoDaParcela(p: Pick<ParcelaDaLocacao, "vencimento"> & { paga_com_caucao?: boolean }): string {
  return p.paga_com_caucao ? dataCompleta(p.vencimento) : dataCurta(p.vencimento);
}

/** O que a locação mostra sobre o cancelamento: a multa e o valor a devolver são sempre a estimativa para a data (T-116). */
export function textoDaEstimativa(data: string | null): string {
  return data ? `Estimativa para ${dataCurta(data)}. O valor final sai na devolução.` : "Estimativa. O valor final sai na devolução.";
}

const ROTULO_VISTORIA_DA_TROCA: Record<"rascunho" | "concluida" | "descartada", string> = { rascunho: "Em andamento", concluida: "Concluída", descartada: "Descartada" };
export const rotuloDaVistoriaDaTroca = (status: keyof typeof ROTULO_VISTORIA_DA_TROCA) => ROTULO_VISTORIA_DA_TROCA[status];
