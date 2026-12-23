"use client";

import { Aviso, CaixaDeMarcar } from "@/design-system";
import type { CompraSimulada } from "@/lib/compra-da-venda";
import { textoDosJuros } from "@/lib/precos-veiculo";

/** VEN-30 e VEN-04: a confirmação dos juros acima de 1% ao mês. O texto da caixa e o aviso fixo vêm da API. */
export function ConfirmarJuros({ compra, marcado, aoMudar }: { compra: CompraSimulada; marcado: boolean; aoMudar: (m: boolean) => void }) {
  if (!compra.pede_confirmacao_juros) return null;
  return (
    <div className="flex flex-col gap-3">
      <Aviso tom="atencao">{compra.aviso_juros ?? "Locadora não é financeira: juros acima de 1% ao mês (12% ao ano) pedem confirmação. Valide o contrato com seu advogado."}</Aviso>
      <CaixaDeMarcar marcado={marcado} aoMudar={aoMudar} rotulo={compra.confirmacao_juros_texto ?? `Entendo e confirmo os juros de ${textoDosJuros(compra.juros_mes_pct)} ao mês`} />
    </div>
  );
}
