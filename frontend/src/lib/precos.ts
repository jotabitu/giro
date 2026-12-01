import type { CobrancaDoExtra } from "@/lib/api";

// Extras da locação (LOC-02). A tela só formata e converte o que a pessoa digita; quem valida e calcula é a API.

/** 300 vira "3,00", o texto que vai no campo de valor. */
export function reaisDoCentavos(centavos: number): string {
  return (centavos / 100).toFixed(2).replace(".", ",");
}

export const ROTULO_DA_COBRANCA: Record<CobrancaDoExtra, string> = { por_periodo: "Por período", unica: "Única" };
