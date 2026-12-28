// Vendas (VEN-01 a VEN-19). Preço final, saldo, parcelas, comissão, "precisa do gerente", forma e situação vêm prontos da API
// (docs/api/vendas.md); aqui só rótulos, tons e formatação do que a pessoa digita. Nenhuma conta de negócio.
import type { QueryClient } from "@tanstack/react-query";
import type { CalculoDaVenda, FormaDaVenda, StatusDaVenda, Venda } from "@/lib/api";
import type { CompraSimulada, ParcelamentoSimulado } from "@/lib/compra-da-venda";
import { dataCurta, dinheiro } from "@/lib/formatos";
import { ROTULO_DA_PERIODICIDADE_DA_COMPRA, textoDosJuros } from "@/lib/precos-veiculo";

export const FORMAS: { valor: FormaDaVenda; titulo: string; apoio: string }[] = [
  { valor: "a_vista", titulo: "À vista", apoio: "Pix ou TED" },
  { valor: "entrada_parcelas", titulo: "Entrada + parcelas", apoio: "Entrada e parcelas diárias, semanais, quinzenais ou mensais." },
];

/** Os estados em que a venda ainda está em andamento (VEN-13). */
export const EM_ANDAMENTO: StatusDaVenda[] = ["interessado", "proposta", "negociacao", "aguardando_aprovacao"];

/** Tom do selo da situação: a API manda o texto (`situacao_texto`); o tom só acompanha o estado. */
export function tomDaVenda(status: StatusDaVenda): "neutro" | "alerta" | "sucesso" | "info" {
  switch (status) {
    case "aguardando_aprovacao":
      return "alerta";
    case "vendida":
      return "sucesso";
    case "proposta":
    case "negociacao":
      return "info";
    default:
      return "neutro";
  }
}

const DIA_MS = 86_400_000;
const diaLocal = (d: Date) => new Intl.DateTimeFormat("en-CA", { timeZone: "America/Sao_Paulo" }).format(d);

/** Último contato (VEN-16): "há 20 min", "há 1 h", "ontem", "há 8 dias". */
export function ultimoContato(iso: string | null | undefined, agora: Date): string {
  if (!iso) return "—";
  const quando = new Date(iso);
  const min = Math.max(0, Math.floor((agora.getTime() - quando.getTime()) / 60_000));
  if (min < 1) return "agora há pouco";
  if (min < 60) return `há ${min} min`;
  const hoje = diaLocal(agora);
  if (diaLocal(quando) === hoje) return min < 12 * 60 ? `há ${Math.floor(min / 60)} h` : "hoje";
  const dias = Math.round((Date.parse(hoje) - Date.parse(diaLocal(quando))) / DIA_MS);
  return dias === 1 ? "ontem" : `há ${dias} dias`;
}

const MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];

/** "2026-10-07" → "outubro". */
export const mesPorExtenso = (hoje: string): string => MESES[Number(hoje.slice(5, 7)) - 1] ?? "";
/** "2026-10-07" → "2026-10" (o `?mes=` da lista). */
export const mesDoDia = (hoje: string): string => hoje.slice(0, 7);
export const comMaiuscula = (t: string): string => t.charAt(0).toUpperCase() + t.slice(1);

/** "8" ou "8,5" (o que se digita) → "8.00" e "8.50", como a API recebe. Vazio é 0. A API confere o limite. */
export function pctDoCampo(t: string): string {
  const limpo = t.replace(/[^\d,.]/g, "").replace(",", ".");
  if (!limpo) return "0";
  const n = Number(limpo);
  return Number.isFinite(n) ? n.toFixed(2) : limpo;
}

/** "8.00" → "8%", "7.50" → "7,5%": o desconto como ele aparece no campo. */
export function campoDoPct(pct: string | null | undefined): string {
  if (!pct) return "";
  const n = Number(pct);
  return n === 0 ? "" : `${String(n).replace(".", ",")}%`;
}

/** O desconto digitado com o "%" no fim, ao sair do campo ("8" → "8%"). Só formata. */
export function comPorcento(t: string): string {
  const limpo = t.replace(/[^\d,]/g, "");
  return limpo ? `${limpo}%` : "";
}


/** "8.00" → "8%", "7.50" → "7,5%": o percentual que a API manda, sem arredondar. */
export const pctTexto = (pct: string): string => `${Number(pct).toLocaleString("pt-BR", { maximumFractionDigits: 2 })}%`;

/** "8.30" → "8,30%": o percentual do preço final digitado vem com 2 casas sempre (VEN-02, T-545). */
export const pctComDuasCasas = (pct: string): string => `${Number(pct).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}%`;

/** O rótulo do desconto no resumo: 2 casas quando o preço final foi o digitado, como a API manda. */
const rotuloDoDesconto = (c: { desconto_pct: string; desconto_por?: string }): string => `Desconto ${c.desconto_por === "preco_final" ? pctComDuasCasas(c.desconto_pct) : pctTexto(c.desconto_pct)}`;

/** O resumo da proposta, linha por linha, como a API calculou (VEN-02, VEN-04, FIN-09). */
export function linhasDoResumo(c: { preco_tabela_centavos: number | null } & { desconto_por?: string } & Pick<CalculoDaVenda, "desconto_pct" | "desconto_centavos" | "preco_final_centavos" | "forma" | "entrada_centavos" | "num_parcelas" | "parcela_centavos" | "ultima_parcela_centavos" | "comissao_centavos">, parcelamento?: ParcelamentoSimulado | null): { rotulo: string; valor: string }[] {
  const linhas = [{ rotulo: "Preço de tabela", valor: c.preco_tabela_centavos != null ? dinheiro(c.preco_tabela_centavos) : "" }];
  if (c.desconto_centavos > 0) linhas.push({ rotulo: rotuloDoDesconto(c), valor: `− ${dinheiro(c.desconto_centavos)}` });
  linhas.push({ rotulo: "Preço final", valor: dinheiro(c.preco_final_centavos) });
  if (c.forma === "entrada_parcelas" && parcelamento) {
    linhas.push(...linhasDoParcelamento(parcelamento));
  } else if (c.forma === "entrada_parcelas") {
    if (c.entrada_centavos != null) linhas.push({ rotulo: "Entrada", valor: dinheiro(c.entrada_centavos) });
    if (c.num_parcelas && c.parcela_centavos != null) {
      linhas.push({ rotulo: "Saldo", valor: `${c.num_parcelas} × ${dinheiro(c.parcela_centavos)}` });
      // A diferença de centavos vai na última (VEN-04), numa linha própria para o saldo caber numa linha só.
      if (c.ultima_parcela_centavos != null && c.ultima_parcela_centavos !== c.parcela_centavos) linhas.push({ rotulo: "Última parcela", valor: dinheiro(c.ultima_parcela_centavos) });
    }
  }
  linhas.push({ rotulo: "Comissão", valor: dinheiro(c.comissao_centavos) });
  return linhas;
}

const plural = (p: string) => (ROTULO_DA_PERIODICIDADE_DA_COMPRA[p as keyof typeof ROTULO_DA_PERIODICIDADE_DA_COMPRA] ?? p).toLowerCase();

/** "28.76" → "28,8% sobre o pago" (a API manda a margem; a tela só formata). */
const textoDaMargem = (pct: string): string => `${Number(pct).toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 })}% sobre o pago`;

/** A entrada + parcelas da venda normal (VEN-04, T-544), como a API simulou: financiado, parcelas, juros ao mês e ao ano, total a prazo. Lucro e margem só para quem vê o custo (USR-09). */
export function linhasDoParcelamento(p: ParcelamentoSimulado): { rotulo: string; valor: string }[] {
  const linhas: { rotulo: string; valor: string }[] = [];
  if (p.entrada_centavos > 0) linhas.push({ rotulo: "Entrada", valor: dinheiro(p.entrada_centavos) });
  linhas.push({ rotulo: "Financiado", valor: dinheiro(p.financiado_centavos) });
  linhas.push({ rotulo: "Parcelas", valor: `${p.parcelas}× ${plural(p.periodicidade)} de ${dinheiro(p.parcela_centavos)}` });
  // A diferença de centavos vai na última (VEN-04), numa linha própria.
  if (p.ultima_parcela_centavos !== p.parcela_centavos) linhas.push({ rotulo: "Última parcela", valor: dinheiro(p.ultima_parcela_centavos) });
  linhas.push({ rotulo: "Juros", valor: `${textoDosJuros(p.juros_mes_pct)} ao mês (${textoDosJuros(p.juros_ano_pct)} ao ano)` });
  linhas.push({ rotulo: "Total a prazo", valor: dinheiro(p.total_a_prazo_centavos) });
  linhas.push({ rotulo: "Juros no prazo", valor: dinheiro(p.juros_no_prazo_centavos) });
  if (p.lucro_centavos != null) linhas.push({ rotulo: `Lucro${p.margem_sobre_pago_pct != null && !p.sem_custo_compra ? ` · ${textoDaMargem(p.margem_sobre_pago_pct)}` : ""}`, valor: dinheiro(p.lucro_centavos) });
  return linhas;
}

/** O resumo da proposta da locação com compra (VEN-30): tudo como a API simulou; sem comissão de venda (VEN-29). Custo e lucro só vêm para quem os vê. */
export function linhasDoResumoDaCompra(c: { preco_tabela_centavos: number | null; desconto_pct: string; desconto_por?: string; desconto_centavos: number; preco_final_centavos: number }, compra: CompraSimulada | null, periodicidade: string): { rotulo: string; valor: string }[] {
  const linhas = [{ rotulo: "Preço de tabela", valor: c.preco_tabela_centavos != null ? dinheiro(c.preco_tabela_centavos) : "" }];
  if (c.desconto_centavos > 0) linhas.push({ rotulo: rotuloDoDesconto(c), valor: `− ${dinheiro(c.desconto_centavos)}` });
  linhas.push({ rotulo: "Preço final", valor: dinheiro(c.preco_final_centavos) });
  if (!compra) return linhas;
  linhas.push({ rotulo: "Financiado (preço final − entrada)", valor: dinheiro(compra.financiado_centavos) });
  const n = compra.nas_periodicidades.find((p) => p.periodicidade === periodicidade)?.parcelas;
  linhas.push({ rotulo: "Parcela do cliente", valor: n ? `${n} × ${dinheiro(compra.parcela_cliente_centavos)}` : dinheiro(compra.parcela_cliente_centavos) });
  linhas.push({ rotulo: "Recebe pela moto", valor: dinheiro(compra.recebe_pela_moto_centavos) });
  linhas.push({ rotulo: "Juros no prazo", valor: dinheiro(compra.juros_no_prazo_centavos) });
  if (compra.lucro_centavos != null) {
    const margem = compra.margem_sobre_pago_pct != null && !compra.sem_custo_compra ? ` · ${Number(compra.margem_sobre_pago_pct).toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 })}% sobre o pago` : "";
    linhas.push({ rotulo: `Lucro${margem}`, valor: dinheiro(compra.lucro_centavos) });
  }
  return linhas;
}

/** "VEN-0177 · Bruna": o código e o primeiro nome de quem vende. */
export const codigoEVendedor = (v: Pick<Venda, "codigo" | "vendedor" | "locacao"> & { origem_site?: Venda["origem_site"] }): string =>
  [v.locacao ? `${v.codigo} · ${v.locacao.codigo}` : v.codigo, v.vendedor && !v.locacao ? v.vendedor.nome.split(" ")[0] : v.origem_site ? "sem vendedor" : null].filter(Boolean).join(" · ");

/** "Enviada em 07 out" / "Vence em 14 out" (VEN-13): só as datas da API; a frase com o e-mail entra com a 1c. */
export const dataDaProposta = (iso: string | null | undefined): string | null => (iso ? dataCurta(iso) : null);

/** Depois de qualquer ação na venda: a lista, o detalhe, as aprovações e os contadores do menu. */
export function atualizarVendas(cliente: QueryClient): Promise<unknown> {
  return Promise.all(["vendas", "venda", "aprovacoes", "contadores"].map((k) => cliente.invalidateQueries({ queryKey: [k] })));
}

/** Link do WhatsApp do aparelho (VEN-16): nada sai pelo sistema. Só para o interessado, que traz o celular. */
export const linkDoWhatsApp = (celular: string): string => `https://wa.me/55${celular.replace(/\D/g, "")}`;
