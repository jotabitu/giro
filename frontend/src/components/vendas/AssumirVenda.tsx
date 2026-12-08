"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Button, Aviso } from "@/design-system";
import { vendas } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { atualizarVendas } from "@/lib/vendas";

/**
 * "Assumir" a venda que veio do site e está sem vendedor (VEN-28). A API manda `acoes.assumir.permitido`; quem assume vira o vendedor.
 * Se outra pessoa assumiu antes, a API responde 409 com "Esta venda já foi assumida por ...": a tela mostra a mensagem e recarrega.
 */
export function useAssumirVenda() {
  const cliente = useQueryClient();
  const m = useMutation({
    mutationFn: (id: number) => vendas.assumir(id),
    // Com sucesso ou com o 409, a lista e a venda recarregam: o botão some e o vendedor aparece.
    onSettled: () => atualizarVendas(cliente),
  });
  return { assumir: (id: number) => m.mutate(id), ocupado: m.isPending, erro: m.isError ? mensagemDoErro(m.error) : null, limpar: () => m.reset() };
}

export function BotaoAssumir({ aoAssumir, ocupado, rotulo }: { aoAssumir: () => void; ocupado?: boolean; rotulo: string }) {
  return (
    <Button variante="solido" compacto disabled={ocupado} onClick={aoAssumir} aria-label={rotulo}>
      Assumir
    </Button>
  );
}

export function AvisoDeAssumir({ erro }: { erro: string | null }) {
  return erro ? <Aviso tom="critico">{erro}</Aviso> : null;
}
