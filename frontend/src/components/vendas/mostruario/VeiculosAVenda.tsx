"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import { Button, Aviso } from "@/design-system";
import { vendas, type CartaoDoMostruario, type Mostruario } from "@/lib/api";
import { copiarQuandoChegar } from "@/lib/area-de-transferencia";
import { mensagemDoErro } from "@/lib/erros";
import { useFilial } from "@/lib/filial-escolhida";
import { baixarArquivo, linkDosEscolhidos, pdfDosEscolhidos, textoDosEscolhidos } from "@/lib/mostruario";
import { useSessao } from "@/lib/sessao";
import { CartaoDoMostruario as CartaoNaGrade } from "./CartaoDoMostruario";
import { ConfigurarVitrine } from "./ConfigurarVitrine";
import { FaixaDaVitrine } from "./FaixaDaVitrine";
import { MostrarAoCliente } from "./MostrarAoCliente";

// Veículos à venda: mostruário e vitrine (T-418, ADR 0044, VEN-20 a VEN-23).
// Referência: docs/telas/html/Vitrine-Desktop.dc.html e -Mobile.dc.html. A API monta tudo: cartões, textos,
// faixa e o que cada perfil e plano pode fazer (`acoes`); a tela só mostra e manda o pedido.

const CHAVE = ["vendas", "mostruario"] as const;
const nomeDoPdf = (ids: number[], placa: string) => (ids.length === 1 ? `veiculo-${placa}.pdf` : "veiculos-a-venda.pdf");

export function VeiculosAVenda() {
  const { eu } = useSessao();
  const cliente = useQueryClient();
  const filial = useFilial()?.nome ?? eu.filiais[0]?.nome;
  const consulta = useQuery({ queryKey: CHAVE, queryFn: () => vendas.mostruario(), placeholderData: (a) => a });
  const m = consulta.data;
  const [escolhidos, setEscolhidos] = useState<number[]>([]);
  const [vendo, setVendo] = useState<number | null>(null);
  const [configurando, setConfigurando] = useState(false);
  const [aviso, setAviso] = useState<string | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  // O veículo que saiu do mostruário (vendido, voltou para a frota) sai da escolha.
  useEffect(() => {
    if (!m) return;
    const ids = new Set(m.veiculos.map((c) => c.id));
    setEscolhidos((atual) => (atual.every((id) => ids.has(id)) ? atual : atual.filter((id) => ids.has(id))));
  }, [m]);

  const guardar = (novo: Mostruario) => cliente.setQueryData(CHAVE, novo);
  const falhou = (e: unknown) => {
    setAviso(null);
    setErro(mensagemDoErro(e));
  };
  const deu = (texto: string | null) => {
    setErro(null);
    setAviso(texto);
  };

  const noSite = useMutation({
    mutationFn: ({ c, ligar }: { c: CartaoDoMostruario; ligar: boolean }) => vendas.noSite(c.id, ligar),
    // O destaque e a faixa também mudam: a leitura inteira volta da API.
    onSuccess: () => {
      deu(null);
      return cliente.invalidateQueries({ queryKey: CHAVE });
    },
    onError: falhou,
  });
  const destacar = useMutation({
    mutationFn: (c: CartaoDoMostruario) => vendas.destacar(c.id),
    onSuccess: (novo) => {
      deu(null);
      guardar(novo);
    },
    onError: falhou,
  });
  const publicar = useMutation({
    mutationFn: (ligar: boolean) => vendas.publicarVitrine(ligar),
    onSuccess: () => {
      deu(null);
      return cliente.invalidateQueries({ queryKey: CHAVE });
    },
    onError: falhou,
  });
  const pdf = useMutation({
    mutationFn: async (ids: number[]) => ({ ...(await vendas.pdfDoMostruario(ids)), ids }),
    onSuccess: ({ arquivo, mensagem, ids }) => {
      const primeiro = m?.veiculos.find((c) => c.id === ids[0]);
      baixarArquivo(arquivo, nomeDoPdf(ids, primeiro?.placa ?? String(ids[0])));
      deu(mensagem);
    },
    // O veículo deixou de ser vendável (404, VEN-01): a tela recarrega o mostruário.
    onError: (e) => {
      falhou(e);
      void cliente.invalidateQueries({ queryKey: CHAVE });
    },
  });
  const selecao = useMutation({
    mutationFn: async (ids: number[]) => {
      // A cópia começa no clique, antes da resposta (Safari, T-252).
      const pedido = vendas.selecaoDoMostruario(ids);
      const copia = copiarQuandoChegar(pedido.then((r) => r.link));
      copia.catch(() => undefined);
      const r = await pedido;
      const copiou = await copia.then(() => true, () => false);
      return { r, copiou };
    },
    onSuccess: ({ r, copiou }) => deu(copiou ? r.mensagem : `Não deu para copiar sozinho. Copie o link: ${r.link}`),
    onError: (e) => {
      falhou(e);
      void cliente.invalidateQueries({ queryKey: CHAVE });
    },
  });

  const cartoes = useMemo(() => m?.veiculos ?? [], [m]);
  const escolhidosNaTela = useMemo(() => escolhidos.flatMap((id) => cartoes.find((c) => c.id === id) ?? []), [escolhidos, cartoes]);
  // Na ordem do mostruário, que é a ordem do PDF e da página da seleção (VEN-21).
  const idsNaOrdem = cartoes.filter((c) => escolhidos.includes(c.id)).map((c) => c.id);
  const link = linkDosEscolhidos(escolhidosNaTela, cartoes);
  const pdfDeVarios = pdfDosEscolhidos(escolhidos.length, m?.pdf_de_varios);
  const ocupado = noSite.isPending || destacar.isPending || publicar.isPending || pdf.isPending || selecao.isPending;
  const cartaoVisto = cartoes.find((c) => c.id === vendo) ?? null;
  const vitrine = m?.vitrine;

  const copiarLinkDe = (c: CartaoDoMostruario) => {
    const endereco = c.acoes.enviar_link?.link;
    if (!endereco) return;
    copiarQuandoChegar(Promise.resolve(endereco)).then(
      () => deu(`Link copiado: ${endereco}`),
      () => deu(`Não deu para copiar sozinho. Copie o link: ${endereco}`),
    );
  };

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="m-0 text-body text-ink-muted">{["Vendas", filial].filter(Boolean).join(" · ")}</p>
          <h1 className="text-title md:text-display">Vitrine</h1>
        </div>
        {vitrine?.acoes.configurar && (
          <Button variante="solido" aria-expanded={configurando} aria-controls="configurar-vitrine" onClick={() => setConfigurando((v) => !v)}>
            {configurando ? "Fechar configurações" : "Configurar vitrine"}
          </Button>
        )}
      </header>

      {vitrine && <FaixaDaVitrine faixa={vitrine} ocupado={ocupado} aoPublicar={(ligar) => publicar.mutate(ligar)} />}
      {vitrine?.acoes.configurar && configurando && (
        <div id="configurar-vitrine">
          <ConfigurarVitrine />
        </div>
      )}

      <section className="wl-panel flex flex-col gap-4" aria-label="Mostruário">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="m-0 text-heading md:text-[24px] md:leading-[30px]">Mostruário</h2>
            <p className="m-0 text-body text-ink-muted">{m?.texto_topo ?? "Entram aqui os veículos com status à venda. Mostre ao cliente, mande o link ou o PDF."}</p>
          </div>
          <div className="flex w-full flex-wrap items-center gap-2 rounded-pill bg-surface-sunken py-1 pl-4 pr-1 md:w-auto">
            <span className="mr-auto text-body" role="status">
              {textoDosEscolhidos(escolhidos.length)}
            </span>
            {link && (
              <Button variante="solido" compacto disabled={!link.permitido || ocupado} onClick={() => selecao.mutate(idsNaOrdem)}>
                Enviar link
              </Button>
            )}
            <Button compacto disabled={!pdfDeVarios.permitido || ocupado} onClick={() => pdf.mutate(idsNaOrdem)}>
              Baixar PDF
            </Button>
          </div>
        </div>
        {link && !link.permitido && link.motivo && <p className="m-0 text-caption text-ink-muted">{link.motivo}</p>}
        {pdfDeVarios.motivo && <p className="m-0 text-caption text-ink-muted">{pdfDeVarios.motivo}</p>}

        {aviso && (
          <div role="status" className="rounded-md bg-success-soft px-3.5 py-2.5 text-body text-success-ink [overflow-wrap:anywhere]">
            {aviso}
          </div>
        )}
        {erro && <Aviso tom="critico">{erro}</Aviso>}

        {consulta.isPending && (
          <p className="m-0 py-6 text-center text-body text-ink-muted" aria-busy="true">
            Carregando os veículos…
          </p>
        )}
        {consulta.isError && !m && (
          <p role="alert" className="m-0 text-body">
            {mensagemDoErro(consulta.error)}
          </p>
        )}
        {m && cartoes.length === 0 && <p className="m-0 py-6 text-center text-body text-ink-muted">{m.vazio}</p>}
        {cartoes.length > 0 && (
          <div className="grid gap-3 [grid-template-columns:repeat(auto-fill,minmax(260px,1fr))]">
            {cartoes.map((c) => (
              <CartaoNaGrade
                key={c.id}
                c={c}
                escolhido={escolhidos.includes(c.id)}
                ocupado={ocupado}
                aoEscolher={(x, marcar) => {
                  setAviso(null); // o aviso era da escolha anterior
                  setEscolhidos((atual) => (marcar ? [...atual, x.id] : atual.filter((id) => id !== x.id)));
                }}
                aoMostrar={(x) => setVendo(x.id)}
                aoEnviarLink={copiarLinkDe}
                aoBaixarPdf={(x) => pdf.mutate([x.id])}
                aoLigarNoSite={(x, ligar) => noSite.mutate({ c: x, ligar })}
                aoDestacar={(x) => destacar.mutate(x)}
              />
            ))}
          </div>
        )}
      </section>

      <MostrarAoCliente cartao={cartaoVisto} aoFechar={() => setVendo(null)} />
    </div>
  );
}
