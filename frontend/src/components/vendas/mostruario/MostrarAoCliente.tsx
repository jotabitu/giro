"use client";

import { useQuery } from "@tanstack/react-query";
import { Button, Dialogo } from "@/design-system";
import { VisualizadorDeFotos } from "@/components/frota/VisualizadorDeFotos";
import { veiculos, type CartaoDoMostruario } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { dinheiro, placa as placaFormatada } from "@/lib/formatos";

// VEN-21, "Mostrar ao cliente": o veículo em tela cheia, com as fotos da galeria (capa primeiro) e, abaixo, marca e modelo,
// ano, km, placa e preço, com "Fechar". Usa o visualizador da galeria da ficha (T-437). Nada é gravado.

const SEM_FOTO = "Este veículo ainda não tem fotos.";

function Dados({ c, aoFechar }: { c: CartaoDoMostruario; aoFechar: () => void }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-3">
      <div className="min-w-0">
        <h3 className="m-0 text-heading md:text-title">{c.marca_modelo}</h3>
        <p className="m-0 text-body text-ink-muted">
          {c.ano_modelo} · {c.km_texto} · <span className="wl-mono">{placaFormatada(c.placa)}</span>
        </p>
      </div>
      <div className="flex w-full items-center justify-between gap-4 md:w-auto">
        <span className="whitespace-nowrap text-title font-semibold md:text-display">{c.valor_venda_centavos === null ? "—" : dinheiro(c.valor_venda_centavos)}</span>
        <Button variante="solido" onClick={aoFechar}>
          Fechar
        </Button>
      </div>
    </div>
  );
}

export function MostrarAoCliente({ cartao, aoFechar }: { cartao: CartaoDoMostruario | null; aoFechar: () => void }) {
  const id = cartao?.id;
  const fotos = useQuery({ queryKey: ["veiculos", id, "fotos", "cliente"], queryFn: () => veiculos.fotos(id!), enabled: id !== undefined, gcTime: 0 });
  if (!cartao) return null;
  const lista = fotos.data?.fotos.filter((f) => f.url) ?? [];
  const rodape = <Dados c={cartao} aoFechar={aoFechar} />;
  if (lista.length > 0) {
    return (
      <VisualizadorDeFotos
        aberto
        aoFechar={aoFechar}
        origem={cartao.marca_modelo}
        legenda={(_, i, total) => `Foto ${i + 1} de ${total}`}
        fotos={lista}
        inicial={0}
        aoAtualizarLinks={() => void fotos.refetch()}
        paraCliente
        rodape={rodape}
      />
    );
  }
  return (
    <Dialogo aberto aoFechar={aoFechar} titulo={cartao.marca_modelo} tamanho="amplo">
      <div className="flex h-full min-h-0 flex-1 flex-col gap-3">
        <div className="grid min-h-[240px] flex-1 place-items-center rounded-md bg-surface-sunken p-6 text-center text-body text-ink-muted">
          {fotos.isPending ? <span aria-busy="true">Carregando as fotos…</span> : fotos.isError ? <span role="alert">{mensagemDoErro(fotos.error)}</span> : SEM_FOTO}
        </div>
        {rodape}
      </div>
    </Dialogo>
  );
}
