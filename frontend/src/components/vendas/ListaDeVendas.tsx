"use client";

import { useQuery, type UseQueryResult } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { Button, CelulaDupla, DataTable, Icone, SearchField, SegmentedControl, StatusBadge, type ColunaTabela } from "@/design-system";
import { Paginacao, usePaginaLocal } from "@/components/lista/Paginacao";
import { vendas, type FiltroDeVendas, type ListaDeVendas as ListaDeVendasDaApi, type Venda } from "@/lib/api";
import { useAgora, useAmbiente } from "@/lib/ambiente";
import { useAtrasado, useCelular } from "@/lib/atrasado";
import { mensagemDoErro } from "@/lib/erros";
import { useFilial } from "@/lib/filial-escolhida";
import { useFiltrosNaUrl } from "@/lib/filtros-url";
import type { AoIrPagina } from "@/lib/paginacao";
import { dataCompleta, dinheiro, dinheiroSemZeros, placa } from "@/lib/formatos";
import { useSessao } from "@/lib/sessao";
import { BotaoDoContrato } from "./AssinaturaDaVenda";
import { AvisoDeAssumir, BotaoAssumir, useAssumirVenda } from "./AssumirVenda";
import { MetasDeVendas } from "./MetasDeVendas";
import { NumerosDeVendas } from "./NumerosDeVendas";
import { codigoEVendedor, comMaiuscula, mesDoDia, mesPorExtenso, tomDaVenda, ultimoContato } from "@/lib/vendas";

// Referência: docs/telas/html/Vendas-Desktop.dc.html e Vendas-Mobile.dc.html (T-503, VEN-08 a VEN-19; T-420, VEN-11).
// Fases 1a e 1b da T-502: propostas abertas (com as abas), transferências pendentes (quitação e balcão) e vendidas do mês,
// com o contrato da venda de balcão. Forma e situação vêm prontas (`forma_texto`, `situacao_texto`).
// Fase 1c: os números do topo, o funil, a meta e o total das vendidas vêm de `GET /api/vendas/resumo/`; a tela não
// soma nem calcula nada.

type Aba = "todas" | "minhas" | "aguardando" | "perdidas";

const ABAS: { valor: Aba; rotulo: string; curto: string; filtro: FiltroDeVendas }[] = [
  { valor: "todas", rotulo: "Todas", curto: "Todas", filtro: { aba: "abertas" } },
  { valor: "minhas", rotulo: "Minhas", curto: "Minhas", filtro: { aba: "minhas" } },
  { valor: "aguardando", rotulo: "Aguardando gerente", curto: "Gerente", filtro: { aba: "aguardando" } },
  { valor: "perdidas", rotulo: "Perdidas", curto: "Perdidas", filtro: { status: "perdida" } },
];

const abaDaUrl = (v: string | null): Aba => (ABAS.some((a) => a.valor === v) ? (v as Aba) : "todas"); // "propostas" (menu) = todas

/** No cartão cinza do celular, a etiqueta neutra usa o fundo `surface` para não sumir. */
const noCartaoCinza = (tom: ReturnType<typeof tomDaVenda>) => (tom === "neutro" ? "superficie" : tom);

function Situacao({ v, noCartao }: { v: Venda; noCartao?: boolean }) {
  return (
    <StatusBadge tom={noCartao ? noCartaoCinza(tomDaVenda(v.status)) : tomDaVenda(v.status)} compacto>
      {v.situacao_texto}
    </StatusBadge>
  );
}

const situacaoDaTransferencia = (v: Venda) => (v.transferencia.pendente ? "Falta a transferência no Detran" : `Transferência feita em ${v.transferencia.feita_em ? dataCompleta(v.transferencia.feita_em) : "—"}`);

/** A venda da quitação abre pela locação; a de balcão, pela própria tela. Nas propostas e vendidas, o botão é quieto. */
function Abrir({ v, rotulo, quieto }: { v: Venda; rotulo: string; quieto?: boolean }) {
  const classe = `wl-btn wl-btn--sm whitespace-nowrap no-underline${quieto ? " wl-btn--quiet" : ""}`;
  if (v.locacao)
    return (
      <Link href={`/locacoes/${v.locacao.id}`} className={classe}>
        Abrir locação
      </Link>
    );
  return (
    <Link href={`/vendas/${v.id}`} className={classe} aria-label={`${rotulo} ${v.codigo}`}>
      {rotulo}
    </Link>
  );
}

// `comprador_nome`: o cliente, ou o interessado sem cadastro (VEN-14); a API escolhe.
/** VEN-29: a venda da locação com compra (um registro só, que segue a locação). */
const daLocacao = (v: Venda) => v.tipo_contrato === "locacao_compra";

/** A etiqueta do tipo de contrato, com o texto da API; outra coisa que a origem (balcão ou site). */
function TipoDeContrato({ v, noCartao }: { v: Venda; noCartao?: boolean }) {
  return (
    <StatusBadge tom={daLocacao(v) ? "info" : noCartao ? "superficie" : "neutro"} compacto>
      {v.tipo_contrato_rotulo}
    </StatusBadge>
  );
}

// VEN-28: a venda do site mostra a origem e, quando difere do cadastro, o nome digitado (textos prontos da API).
const celulaCliente = (v: Venda) => (
  <CelulaDupla
    // VEN-29: na venda da locação com compra, o detalhe abre pelo nome.
    principal={
      daLocacao(v) ? (
        <Link href={`/vendas/${v.id}`} className="text-ink underline">
          {v.comprador_nome}
        </Link>
      ) : (
        v.comprador_nome
      )
    }
    secundaria={
      <>
        <span className="wl-mono">{codigoEVendedor(v)}</span>
        {v.nome_no_site && <span className="block">Nome no site: {v.nome_no_site}</span>}
        {v.origem_site && <span className="block">Site · {v.origem_site.texto}</span>}
      </>
    }
  />
);

type Assumir = ReturnType<typeof useAssumirVenda>;
const celulaVeiculo = (v: Venda) => (
  <div className="flex flex-col items-start gap-1.5">
    <CelulaDupla principal={<span className="font-normal">{v.veiculo.modelo}</span>} secundaria={placa(v.veiculo.placa)} />
    <TipoDeContrato v={v} />
  </div>
);
const celulaValor = (v: Venda) => <CelulaDupla principal={<span className="font-semibold">{dinheiro(v.preco_final_centavos)}</span>} secundaria={v.forma_texto || null} />;

const COLUNAS_PENDENTES: ColunaTabela<Venda>[] = [
  { chave: "cliente", titulo: "Cliente", celula: celulaCliente },
  { chave: "veiculo", titulo: "Veículo", celula: celulaVeiculo },
  {
    chave: "situacao",
    titulo: "Situação",
    celula: (v) => (
      <StatusBadge tom="alerta" compacto>
        {situacaoDaTransferencia(v)}
      </StatusBadge>
    ),
  },
  { chave: "abrir", titulo: "", celula: (v) => <Abrir v={v} rotulo="Ver venda" /> },
];

const colunasAbertas = (agora: Date, assumir: Assumir): ColunaTabela<Venda>[] => [
  { chave: "cliente", titulo: "Cliente", celula: celulaCliente },
  { chave: "veiculo", titulo: "Veículo", celula: celulaVeiculo },
  { chave: "valor", titulo: "Valor", celula: celulaValor },
  { chave: "situacao", titulo: "Situação", celula: (v) => <Situacao v={v} /> },
  { chave: "contato", titulo: "Último contato", celula: (v) => <span className="text-ink-muted">{ultimoContato(v.ultimo_contato_em, agora)}</span> },
  {
    chave: "abrir",
    titulo: "",
    celula: (v) => (
      <span className="flex items-center justify-end gap-1">
        {v.acoes.assumir.permitido && <BotaoAssumir rotulo={`Assumir ${v.codigo}`} ocupado={assumir.ocupado} aoAssumir={() => assumir.assumir(v.id)} />}
        <Abrir v={v} rotulo="Ver proposta" quieto />
      </span>
    ),
  },
];

const COLUNAS_VENDIDAS: ColunaTabela<Venda>[] = [
  { chave: "cliente", titulo: "Cliente", celula: celulaCliente },
  { chave: "veiculo", titulo: "Veículo", celula: celulaVeiculo },
  { chave: "valor", titulo: "Valor", celula: celulaValor },
  { chave: "situacao", titulo: "Situação", celula: (v) => <Situacao v={v} /> },
  { chave: "comissao", titulo: "Comissão", celula: (v) => (v.comissao_centavos == null ? "—" : dinheiro(v.comissao_centavos)) },
  {
    chave: "abrir",
    titulo: "",
    // VEN-15: a venda de balcão concluída tem o contrato assinado ("Recibo" virou "Contrato").
    celula: (v) => (
      <span className="flex items-center justify-end gap-1">
        {daLocacao(v) && v.locacao ? (
          <Link href={`/locacoes/${v.locacao.id}`} className="wl-btn wl-btn--sm wl-btn--quiet whitespace-nowrap no-underline">
            Ver locação
          </Link>
        ) : (
          <>
            {v.origem === "balcao" && <BotaoDoContrato vendaId={v.id} />}
            <Abrir v={v} rotulo="Ver venda" quieto />
          </>
        )}
      </span>
    ),
  },
];

/** `transferencia`: no bloco das pendentes, o selo é o da transferência; nas outras listas, a situação da venda. */
function CartaoDaVenda({ v, agora, comissao, transferencia, assumir }: { v: Venda; agora: Date; comissao?: boolean; transferencia?: boolean; assumir?: Assumir }) {
  // No bloco das pendentes, a venda da locação abre a ficha, onde se registra a transferência; fora dele, o detalhe.
  const href = transferencia && v.locacao ? `/locacoes/${v.locacao.id}` : `/vendas/${v.id}`;
  return (
    <div className="flex flex-col gap-2">
    <Link href={href} className="flex flex-col gap-2 rounded-lg bg-surface-sunken p-4 text-ink no-underline">
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 flex-col gap-1.5">
          <div>
            <div className="text-body font-medium">{v.comprador_nome}</div>
            <div className="text-caption text-ink-muted">
              {daLocacao(v) ? (
                <>
                  <span className="block">
                    {v.veiculo.modelo} <span className="wl-mono">{placa(v.veiculo.placa)}</span>
                  </span>
                  <span className="wl-mono block">{v.locacao ? `${v.codigo} · ${v.locacao.codigo}` : v.codigo}</span>
                </>
              ) : (
                <>
                  {v.veiculo.modelo} · <span className="wl-mono">{v.locacao ? `${v.codigo} · ${v.locacao.codigo}` : v.codigo}</span>
                </>
              )}
            </div>
            {v.nome_no_site && <div className="text-caption text-ink-muted">Nome no site: {v.nome_no_site}</div>}
            {v.origem_site && <div className="text-caption text-ink-muted">Site · {v.origem_site.texto}</div>}
          </div>
          <div className="flex flex-wrap gap-1.5">
            {transferencia && v.transferencia.pendente ? (
              <StatusBadge tom="alerta" compacto>
                {situacaoDaTransferencia(v)}
              </StatusBadge>
            ) : (
              <Situacao v={v} noCartao />
            )}
            <TipoDeContrato v={v} noCartao />
          </div>
        </div>
        <div className="shrink-0 text-right">
          <div className="text-body font-semibold">{dinheiroSemZeros(v.preco_final_centavos)}</div>
          <div className="text-caption text-ink-muted">{comissao ? (v.comissao_centavos == null ? "" : `comissão ${dinheiro(v.comissao_centavos)}`) : transferencia ? "" : ultimoContato(v.ultimo_contato_em, agora)}</div>
        </div>
      </div>
    </Link>
    {assumir && v.acoes.assumir.permitido && <BotaoAssumir rotulo={`Assumir ${v.codigo}`} ocupado={assumir.ocupado} aoAssumir={() => assumir.assumir(v.id)} />}
    </div>
  );
}

function Lista({ titulo, rotulo, colunas, consulta, vazio, agora, comissao, paginacao, cabeca, resumo, assumir }: { assumir?: Assumir; titulo: string; rotulo: string; colunas: ColunaTabela<Venda>[]; consulta: UseQueryResult<ListaDeVendasDaApi>; vazio: string; agora: Date; comissao?: boolean; paginacao?: { pagina: number; aoIr: AoIrPagina }; cabeca?: ReactNode; resumo?: string }) {
  const d = consulta.data;
  // O número só aparece com a lista inteira na tela (sem próxima página): é a contagem do que está listado, não um total calculado.
  const n = d && !d.proximo && !d.anterior ? d.resultados.length : null;
  return (
    <section className="wl-panel" aria-label={rotulo}>
      <div className="wl-panel__head flex-wrap gap-3">
        <h2 className="wl-panel__title">
          {titulo}
          {n !== null && n > 0 ? ` · ${n}` : ""}
        </h2>
        {cabeca}
        {resumo && <span className="text-caption text-ink-muted">{resumo}</span>}
      </div>
      {consulta.isPending && (
        <p className="text-body text-ink-muted" aria-busy="true">
          Carregando as vendas…
        </p>
      )}
      {consulta.isError && (
        <p role="alert" className="text-body">
          {mensagemDoErro(consulta.error)}
        </p>
      )}
      {d && d.resultados.length === 0 && <p className="py-6 text-center text-body text-ink-muted">{vazio}</p>}
      {d && d.resultados.length > 0 && (
        <>
          <div className="hidden overflow-x-auto md:block">
            <DataTable colunas={colunas} linhas={d.resultados} chaveDaLinha={(v) => String(v.id)} legenda={rotulo} />
          </div>
          <div className="flex flex-col gap-3 md:hidden">
            {d.resultados.map((v) => (
              <CartaoDaVenda key={v.id} v={v} agora={agora} comissao={comissao} assumir={assumir} />
            ))}
          </div>
          {paginacao && (d.proximo || d.anterior) && <Paginacao texto={`Mostrando ${d.resultados.length}`} anterior={d.anterior} proximo={d.proximo} {...paginacao} />}
        </>
      )}
    </section>
  );
}

/** Vendas: propostas abertas, transferências pendentes no Detran e vendidas do mês (VEN-08 a VEN-19, VEN-11). */
export function ListaDeVendas() {
  const { eu } = useSessao();
  const agora = useAgora();
  const hoje = useAmbiente()?.hoje ?? new Date().toISOString().slice(0, 10);
  const mes = mesPorExtenso(hoje);
  const filial = useFilial()?.nome ?? eu.filiais[0]?.nome;
  const { valor, definir } = useFiltrosNaUrl();
  const aba = abaDaUrl(valor("aba"));
  const filtro = ABAS.find((a) => a.valor === aba)?.filtro ?? {};
  const paginaAbertas = usePaginaLocal();
  const paginaVendidas = usePaginaLocal();
  const cursorAbertas = paginaAbertas.cursor;
  const cursorVendidas = paginaVendidas.cursor;

  // A busca vale para as três listas, junto com a aba e o mês; a API acha o cliente, o veículo ou o número.
  const [digitado, setDigitado] = useState("");
  const busca = useAtrasado(digitado.trim());
  const pendentes = useQuery({ queryKey: ["vendas", "pendentes", busca], queryFn: () => vendas.listar({ transferencia_pendente: true, busca }), placeholderData: (a) => a });
  const abertas = useQuery({ queryKey: ["vendas", "abertas", aba, busca, cursorAbertas], queryFn: () => vendas.listar({ ...filtro, busca, cursor: cursorAbertas ?? undefined }), placeholderData: (a) => a });
  const vendidas = useQuery({ queryKey: ["vendas", "vendidas", mesDoDia(hoje), busca, cursorVendidas], queryFn: () => vendas.listar({ aba: "vendidas", mes: mesDoDia(hoje), busca, cursor: cursorVendidas ?? undefined }), placeholderData: (a) => a });
  const resumo = useQuery({ queryKey: ["vendas", "resumo", mesDoDia(hoje)], queryFn: () => vendas.resumo(mesDoDia(hoje)) });
  const assumir = useAssumirVenda();
  const celular = useCelular();
  const [definindoMetas, setDefinindoMetas] = useState(false);
  // VEN-09: quem define a meta é o gerente da filial ou o administrador (a API confere).
  const defineMetas = eu.perfil === "administrador" || eu.perfil === "gerente";
  // O total e a comissão são os do mês inteiro (resumo); com uma busca, a lista é só parte dele e o total sai.
  const vendido = resumo.data?.vendido;
  const totalVendido = vendido && vendido.quantidade > 0 && !busca ? [dinheiro(vendido.soma_centavos), vendido.comissao_centavos > 0 && `comissão ${dinheiro(vendido.comissao_centavos)}`].filter(Boolean).join(" · ") : undefined;
  const pend = pendentes.data?.resultados ?? [];
  const irPara = (a: Aba) => {
    paginaAbertas.voltarAoInicio();
    definir({ aba: a === "todas" ? null : a });
  };

  const transferencias = pend.length > 0 && (
    <section className="wl-panel" aria-label="Transferências pendentes">
      <div className="wl-panel__head">
        <h2 className="wl-panel__title">Transferências pendentes</h2>
        <span className="text-caption text-ink-muted">{pend.length} no Detran</span>
      </div>
      <div className="hidden overflow-x-auto md:block">
        <DataTable colunas={COLUNAS_PENDENTES} linhas={pend} chaveDaLinha={(v) => String(v.id)} legenda="Transferências pendentes" />
      </div>
      <div className="flex flex-col gap-3 md:hidden">
        {pend.map((v) => (
          <CartaoDaVenda key={v.id} v={v} agora={agora} transferencia />
        ))}
      </div>
    </section>
  );

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-title md:text-display">Vendas</h1>
          <p className="m-0 mt-1.5 text-body text-ink-muted">{[comMaiuscula(mes), filial].filter(Boolean).join(" · ")}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {/* No celular, a busca e "Definir metas" (que fica no cartão do vendido) não aparecem, como na referência. */}
          <div className="hidden md:block [&_.wl-search]:w-[260px]">
            <SearchField atalho={false} placeholder="Cliente, veículo ou número" value={digitado} onChange={(e) => (setDigitado(e.target.value), paginaAbertas.voltarAoInicio(), paginaVendidas.voltarAoInicio())} />
          </div>
          {defineMetas && (
            <div className="hidden md:block">
              <Button onClick={() => setDefinindoMetas(true)}>Definir metas</Button>
            </div>
          )}
          {eu.pode.vendas_criar && (
            <Link href="/vendas/nova" className="wl-btn wl-btn--solid">
              <Icone de={Plus} />
              Nova venda
            </Link>
          )}
        </div>
      </header>

      <NumerosDeVendas consulta={resumo} mes={mes} aoDefinirMetas={defineMetas ? () => setDefinindoMetas(true) : undefined} />

      {pendentes.isError && (
        <p role="alert" className="text-body">
          {mensagemDoErro(pendentes.error)}
        </p>
      )}

      <AvisoDeAssumir erro={assumir.erro} />

      {/* A ordem no DOM é a da tela: transferências antes das propostas no desktop, depois no celular. */}
      {!celular && transferencias}

      <Lista
        titulo={aba === "perdidas" ? "Perdidas" : "Propostas abertas"}
        rotulo="Propostas"
        assumir={assumir}
        colunas={colunasAbertas(agora, assumir)}
        consulta={abertas}
        agora={agora}
        paginacao={{ pagina: paginaAbertas.pagina, aoIr: paginaAbertas.aoIr }}
        vazio={aba === "perdidas" ? "Nenhuma venda perdida." : aba === "aguardando" ? "Nenhuma proposta esperando o gerente." : "Nenhuma proposta aberta."}
        cabeca={
          <>
            <div className="hidden md:block">
              <SegmentedControl rotulo="Propostas" opcoes={ABAS.map((a) => ({ valor: a.valor, rotulo: a.rotulo }))} valor={aba} aoMudar={irPara} />
            </div>
            {/* No celular, rótulos curtos para as quatro caberem sem rolar. */}
            <div className="w-full md:hidden [&_.wl-seg]:flex [&_.wl-seg_button]:flex-1 [&_.wl-seg_button]:px-2">
              <SegmentedControl rotulo="Propostas" opcoes={ABAS.map((a) => ({ valor: a.valor, rotulo: a.curto }))} valor={aba} aoMudar={irPara} />
            </div>
          </>
        }
      />

      {celular && transferencias}

      <Lista resumo={totalVendido} titulo={`Vendidas em ${mes}`} rotulo="Vendidas" colunas={COLUNAS_VENDIDAS} consulta={vendidas} agora={agora} comissao paginacao={{ pagina: paginaVendidas.pagina, aoIr: paginaVendidas.aoIr }} vazio={`Nenhuma venda concluída em ${mes}.`} />

      {definindoMetas && <MetasDeVendas mes={mesDoDia(hoje)} nomeDoMes={mes} aoFechar={() => setDefinindoMetas(false)} />}
    </div>
  );
}
