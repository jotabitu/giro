// DADOS FALSOS de docs/api/empresas.md ("Regras de negócio", LOC-18). Só api-falsa.ts importa este arquivo.
import type { RegrasDeNegocio } from "@/lib/api/tipos-configuracoes";
import { pausa } from "./falso";

export const REGRAS_LIGADAS: RegrasDeNegocio = {
  subtitulo: "Ligue ou desligue partes do sistema na sua empresa.",
  pode_mudar: true,
  aviso: null,
  regras: [
    {
      chave: "locacao_compra",
      titulo: "Locação com intenção de compra",
      explicacao: "O cliente paga um número fixo de parcelas e fica com o veículo ao quitar. Cada locação desse tipo também aparece em Vendas.",
      ligada: true,
      desligar: {
        titulo: "Desligar a locação com intenção de compra?",
        texto: "A Nova locação deixa de oferecer a locação com intenção de compra, e os planos de compra dos veículos ficam guardados. As locações desse tipo já confirmadas continuam até o fim, com as parcelas, a quitação e a venda.",
        confirmar: "Desligar",
        cancelar: "Continuar ligada",
      },
    },
  ],
};

let atual = REGRAS_LIGADAS;

export const regrasDeNegocioFalso = {
  async obter(): Promise<RegrasDeNegocio> {
    await pausa();
    return atual;
  },
  async mudar(corpo: { locacao_compra: boolean }): Promise<RegrasDeNegocio> {
    await pausa();
    atual = { ...atual, regras: atual.regras.map((r) => ({ ...r, ligada: corpo.locacao_compra })) };
    return { ...atual, mensagem: `Locação com intenção de compra ${corpo.locacao_compra ? "ligada" : "desligada"}.` };
  },
};
