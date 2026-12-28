"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { Aviso, Button, Etapas, type Etapa } from "@/design-system";
import { ErroApi, vendas, type VendaDetalhe } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { atualizarVendas } from "@/lib/vendas";
import { Painel } from "./AssinaturaDaVenda";

// Referência: docs/telas/html/Venda-Desktop.dc.html e Venda-Mobile.dc.html, passo "3 · Locação" (T-543, VEN-29, LOC-16).
// No lugar da "Assinatura": a locação nasce aqui, em aguardando retirada, e o veículo fica reservado. As recusas (modelo do
// contrato, cadastro, cliente bloqueado, veículo que não pode ser vendido, juros) vêm com a mensagem pronta da API.

const TEXTO_DO_PASSO = "Cria a locação com as condições da proposta, em aguardando retirada. O veículo fica reservado.";

function Recusa({ erro }: { erro: unknown }) {
  // LOC-16: sem o modelo de contrato publicado, a API manda o caminho para publicar um.
  const link = erro instanceof ErroApi && erro.codigo === "LOC-16" && typeof erro.detalhes?.link === "string" ? erro.detalhes.link : null;
  return (
    <Aviso tom="critico">
      {mensagemDoErro(erro)}
      {link && (
        <>
          {" "}
          <Link href={link} className="underline">
            Publicar modelo
          </Link>
        </>
      )}
    </Aviso>
  );
}

/** Passo 3 · Locação da venda com intenção de compra: a locação gerada, ou o botão "Gerar locação". */
export function GerarLocacao({ venda, confirmarJuros }: { venda: VendaDetalhe; confirmarJuros: boolean }) {
  const cliente = useQueryClient();
  const gerar = useMutation({ mutationFn: () => vendas.gerarLocacao(venda.id, confirmarJuros), onSuccess: () => atualizarVendas(cliente) });
  const gerada = venda.locacao;
  if (!gerada && !venda.acoes.gerar_locacao) return null;

  const etapas: Etapa[] = [];
  // Os documentos do cliente têm o painel deles, logo acima (passo 2).
  etapas.push(
    gerada
      ? {
          titulo: `Locação ${gerada.codigo}`,
          texto: venda.situacao_texto,
          estado: "feita",
          acoes: (
            <Link href={`/locacoes/${gerada.id}`} className="wl-btn wl-btn--sm wl-btn--quiet min-h-[44px] no-underline md:min-h-0">
              Ver locação
            </Link>
          ),
        }
      : {
          titulo: "Locação",
          texto: TEXTO_DO_PASSO,
          estado: "atual",
          acoes: (
            <Button variante="solido" compacto disabled={gerar.isPending} onClick={() => gerar.mutate()}>
              {gerar.isPending ? "Gerando…" : "Gerar locação"}
            </Button>
          ),
        },
  );
  return (
    <Painel titulo="Locação">
      <Etapas etapas={etapas} rotulo="Etapas da locação" />
      {gerar.isError && <Recusa erro={gerar.error} />}
    </Painel>
  );
}
