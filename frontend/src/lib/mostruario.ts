import type { CartaoDoMostruario } from "@/lib/api";

// Veículos à venda (T-418, VEN-20 a VEN-23). Textos das regras; o que vale (link, motivo, ações) vem da API.

export const TEXTO_SEM_ESCOLHA = "Escolha veículos para mandar juntos";

export function textoDosEscolhidos(n: number): string {
  if (n === 0) return TEXTO_SEM_ESCOLHA;
  return n === 1 ? "1 escolhido" : `${n} escolhidos`;
}

const SEM_NENHUM_NO_SITE = "Nenhum dos escolhidos está no site.";
/** Motivo só do botão de um veículo; na barra o texto é o de "nenhum no site" (VEN-21). */
const MOTIVO_DO_VEICULO = "Este veículo não está no site.";

/**
 * "Enviar link" da barra dos escolhidos. Sem a ação em nenhum cartão (sem o plano Completo), o botão nem existe (`null`).
 * Liga se algum escolhido pode ter link; o resto fica de fora e a API conta quantos (`VEN-21`). Travado, diz o motivo:
 * o mesmo de todos os cartões (vitrine fora do ar, suporte) ou "Nenhum dos escolhidos está no site.".
 */
export function linkDosEscolhidos(escolhidos: CartaoDoMostruario[], todos: CartaoDoMostruario[] = escolhidos): { permitido: boolean; motivo: string | null } | null {
  // O plano se vê em qualquer cartão: sem `enviar_link` em nenhum, não há vitrine (VEN-23) e o botão nem existe.
  if (todos.every((c) => c.acoes.enviar_link === undefined)) return null;
  const acoes = escolhidos.map((c) => c.acoes.enviar_link);
  if (acoes.length === 0) return { permitido: false, motivo: null };
  if (acoes.some((a) => a?.permitido)) return { permitido: true, motivo: null };
  const motivos = new Set(acoes.map((a) => (a?.motivo && a.motivo !== MOTIVO_DO_VEICULO ? a.motivo : SEM_NENHUM_NO_SITE)));
  return { permitido: false, motivo: motivos.size === 1 ? [...motivos][0]! : SEM_NENHUM_NO_SITE };
}

/**
 * "Baixar PDF" da barra dos escolhidos (VEN-21). Sem escolhidos fica travado; acima do teto que a API manda
 * (`pdf_de_varios`), trava com o motivo dela. O "Enviar link" não tem teto.
 */
export function pdfDosEscolhidos(n: number, teto: { maximo: number; motivo_acima: string } | undefined): { permitido: boolean; motivo: string | null } {
  if (n === 0) return { permitido: false, motivo: null };
  if (teto && n > teto.maximo) return { permitido: false, motivo: teto.motivo_acima };
  return { permitido: true, motivo: null };
}

/** "34 de 40 caracteres." sob o campo (as telas de referência mostram a contagem). */
export function contagemDeCaracteres(valor: string, limite: number): string {
  return `${valor.length} de ${limite} caracteres.`;
}

export const LIMITES_DA_VITRINE = { etiqueta: 40, titulo: 80, texto_apoio: 200 } as const;

/** Entrega o arquivo que a API gerou ao navegador. Nada fica guardado. */
export function baixarArquivo(arquivo: Blob, nome: string): void {
  const url = URL.createObjectURL(arquivo);
  const a = document.createElement("a");
  a.href = url;
  a.download = nome;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
