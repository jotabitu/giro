"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileSpreadsheet, Info, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Button, Dialogo, Icone, LinhaDeLista, ListaDeLinhas, SelectField } from "@/design-system";
import { ErroApi, importacao, type Importacao, type TipoDeImportacao, type TipoVeiculo } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { dataCurta } from "@/lib/formatos";
import { atualDoTipo, COLUNAS_DO_MODELO, emAndamento, MODELO_PARA_BAIXAR, nomeDoModelo, OPCOES_DE_VEICULO, plural, TAMANHO_MAXIMO_DA_PLANILHA, TIPOS_DE_IMPORTACAO } from "@/lib/importacao";
import { ColunasDaPlanilha } from "./ColunasDaPlanilha";
import { ConferenciaDeLinhas } from "./ConferenciaDeLinhas";

/** `erro` vem da API (mensagemDoErro); `texto` é uma frase da própria tela (um `Error` simples cairia na mensagem genérica). */
function Falha({ erro, texto }: { erro?: unknown; texto?: string }) {
  return (
    <p role="alert" className="m-0 rounded-md bg-critical-soft p-3 text-caption text-critical-ink">
      {texto ?? mensagemDoErro(erro)}
    </p>
  );
}

function Nota({ children }: { children: string }) {
  return (
    <p className="m-0 flex items-start gap-2 text-caption text-ink-muted">
      <Icone de={Info} />
      <span>{children}</span>
    </p>
  );
}

/** Bloco das etapas: cinza dentro do cartão no desktop (`.sub` das telas) e cartão branco próprio no celular. */
function Etapa({ titulo, aoLado, className = "", children }: { titulo?: React.ReactNode; aoLado?: React.ReactNode; className?: string; children: React.ReactNode }) {
  return (
    <div className={`flex flex-col gap-3 rounded-[28px] bg-surface p-5 md:rounded-[22px] md:bg-surface-sunken md:p-[18px] ${className}`}>
      {(titulo || aoLado) && (
        <div className="flex items-baseline justify-between gap-3">
          {titulo && <h3 className="m-0 text-body font-semibold">{titulo}</h3>}
          {aoLado}
        </div>
      )}
      {children}
    </div>
  );
}

/** Cartão da coluna do "O que vai acontecer" e do "Quem já é cliente": painel na tela própria, cartão com contorno no assistente. */
const cartao = (assistente: boolean) => (assistente ? "flex flex-col gap-3 rounded-[28px] bg-surface p-5 md:border md:border-line md:p-[22px]" : "wl-panel flex flex-col gap-3");

/** IMP-08: "Veículo de cada modelo", um modelo por linha, Moto ou Carro. A escolha vai para a API na hora. */
function VeiculoDeCadaModelo({ imp }: { imp: Importacao }) {
  const cliente = useQueryClient();
  const modelos = imp.tipos ?? [];
  const escolher = useMutation({
    mutationFn: (m: { marca: string; modelo: string; tipo_veiculo: TipoVeiculo }) => importacao.escolherTipos(imp.id, [m]),
    onSuccess: () => cliente.invalidateQueries({ queryKey: ["importacao"] }),
  });
  const prontos = modelos.reduce((soma, m) => soma + m.veiculos, 0);
  return (
    <Etapa className="max-md:order-4">
      <section aria-label="Veículo de cada modelo" className="flex flex-col gap-1">
        <div className="flex flex-wrap items-baseline gap-2">
          <h3 className="m-0 text-body font-semibold">Veículo de cada modelo</h3>
          <span className="text-caption text-ink-muted">
            {plural(modelos.length, "modelo", "modelos")} · {plural(prontos, "veículo pronto", "veículos prontos")}
          </span>
        </div>
        <p className="m-0 text-caption text-ink-muted">Todos os veículos do mesmo modelo entram com o Veículo que você escolher.</p>
        <ListaDeLinhas rotulo="Modelos da planilha">
          {modelos.map((m) => {
            const nome = nomeDoModelo(m);
            return (
              <LinhaDeLista
                key={nome}
                titulo={<span className="md:text-caption md:font-medium">{nome}</span>}
                apoio={plural(m.veiculos, "veículo", "veículos")}
                acao={
                  <div className="w-full md:w-[130px] md:[&_.wl-field]:!w-[130px] md:[&_.wl-input]:!h-10 md:[&_.wl-input]:!text-[14px]">
                    <SelectField
                      rotulo={`Veículo de ${nome}`}
                      rotuloOculto
                      opcoes={OPCOES_DE_VEICULO}
                      value={m.tipo_veiculo}
                      disabled={escolher.isPending}
                      onChange={(e) => e.target.value && escolher.mutate({ marca: m.marca, modelo: m.modelo, tipo_veiculo: e.target.value as TipoVeiculo })}
                    />
                  </div>
                }
              />
            );
          })}
        </ListaDeLinhas>
        {escolher.isError && <Falha erro={escolher.error} />}
      </section>
    </Etapa>
  );
}

/** IMP-08: a filial da planilha, ou o aviso de que falta filial. Tudo vem de GET /api/importacoes/preparo/. */
function FilialDosVeiculos({ atual, filialId, aoEscolher, erro }: { atual: Importacao | null; filialId: string; aoEscolher: (id: string) => void; erro?: string }) {
  const preparo = useQuery({ queryKey: ["importacao", "preparo"], queryFn: () => importacao.preparo() });
  const p = preparo.data;
  if (!p) return null;
  if (!p.pode_importar && p.motivo)
    return (
      <p role="alert" className="m-0 flex items-start gap-3 rounded-md bg-warning-soft p-3 text-caption text-warning-ink max-md:order-2">
        <Icone de={TriangleAlert} />
        <span>{p.motivo}</span>
      </p>
    );
  // Planilha já enviada: a filial ficou decidida no envio ("Para outra filial, envie outra planilha").
  const enviada = atual && atual.status !== "falhou" && atual.status !== "desfeita" ? atual.filial_padrao : null;
  if (p.pede_filial)
    return (
      <Etapa className="max-md:order-2">
        <SelectField
          cheio
          rotulo="Filial dos veículos"
          vazio="Escolha a filial"
          opcoes={p.filiais.map((f) => ({ valor: String(f.id), rotulo: f.nome }))}
          value={enviada ? String(enviada.id) : filialId}
          disabled={Boolean(enviada)}
          onChange={(e) => aoEscolher(e.target.value)}
          dica="Todos os veículos da planilha entram nela. Para outra filial, envie outra planilha."
          erro={erro}
        />
      </Etapa>
    );
  const nome = enviada?.nome ?? p.filial?.nome;
  return nome ? (
    <Etapa titulo="Filial dos veículos" className="max-md:order-2">
      <Nota>{`Os veículos entram na ${nome}.`}</Nota>
    </Etapa>
  ) : null;
}

/** O número do botão vem de `resumo.a_importar` da API. */
const rotuloDoBotao = (imp: Importacao, importando: boolean): string => {
  const veiculos = imp.tipo === "veiculos";
  return importando ? "Importando…" : `Importar ${plural(imp.resumo.a_importar, veiculos ? "veículo" : "cliente", veiculos ? "veículos" : "clientes")}`;
};

/** "O que vai acontecer" (IMP-14): as frases e o número do botão vêm de `resumo` da API. */
function OQueVaiAcontecer({ imp, aoImportar, importando, assistente }: { imp: Importacao; aoImportar: () => void; importando: boolean; assistente: boolean }) {
  const r = imp.resumo;
  const veiculos = imp.tipo === "veiculos";
  const itens: { tom: string; texto: React.ReactNode }[] = [];
  // Concordância (conferência da T-542, N3): "1 cliente novo entra", "2 clientes novos entram".
  const verbo = (n: number, um: string, varios: string) => (n === 1 ? um : varios);
  if (veiculos) {
    itens.push({ tom: "bg-warning", texto: <><b>{plural(r.novos, "veículo", "veículos")}</b> {verbo(r.novos, "entra", "entram")} como Indisponível “sem preço”. Você liga os planos de cada um na ficha</> });
  } else {
    itens.push({ tom: "bg-success", texto: <><b>{plural(r.novos, "cliente novo", "clientes novos")}</b> {verbo(r.novos, "entra", "entram")} com o cadastro incompleto: as fotos dos documentos e o consentimento se completam na ficha</> });
    if (r.ja_cadastrados > 0) {
      const ja = <b>{plural(r.ja_cadastrados, "já cadastrado", "já cadastrados")}</b>;
      itens.push({ tom: "bg-ink-muted", texto: imp.ja_cadastrados === "pular" ? <>{ja} {verbo(r.ja_cadastrados, "fica como está", "ficam como estão")}</> : <>{ja} {verbo(r.ja_cadastrados, "tem", "têm")} o cadastro completado (pelo CPF)</> });
    }
    if (r.cnh_vencida > 0) itens.push({ tom: "bg-warning", texto: <><b>{r.cnh_vencida} com CNH vencida</b> {verbo(r.cnh_vencida, "entra", "entram")} com aviso; com a CNH vencida há mais de 30 dias, não retira veículo até atualizar</> });
  }
  if (r.com_erro > 0) itens.push({ tom: "bg-critical", texto: <><b>{plural(r.com_erro, "linha com erro", "linhas com erro")}</b> {verbo(r.com_erro, "fica", "ficam")} de fora até você corrigir</> });
  if (veiculos && r.frota_antes !== null && r.frota_depois !== null)
    itens.push({ tom: "bg-ink-muted", texto: <>Frota passa de {r.frota_antes} para <b>{r.frota_depois}</b>{r.limite !== null ? ` de ${r.limite} veículos do plano` : " veículos"}</> });
  if (veiculos && r.acima_do_limite > 0) itens.push({ tom: "bg-warning", texto: <><b>{plural(r.acima_do_limite, "veículo", "veículos")}</b> {verbo(r.acima_do_limite, "fica", "ficam")} acima do limite do plano</> });
  if (!veiculos) itens.push({ tom: "bg-ink-muted", texto: <>Ninguém recebe mensagem agora</> });

  const pronta = imp.status === "validada" || imp.status === "concluida";
  return (
    <section className={`${cartao(assistente)} !gap-1 max-md:order-6`} aria-label="O que vai acontecer">
      <h2 className="m-0 mb-1 text-title">
        <span className="max-md:hidden">4 · </span>O que vai acontecer
      </h2>
      {itens.map((i, n) => (
        <div key={n} className="flex items-start gap-3 border-b border-line py-3 text-caption last:border-b-0">
          <span className={`mt-1.5 size-2.5 shrink-0 rounded-full ${i.tom}`} aria-hidden="true" />
          <span>{i.texto}</span>
        </div>
      ))}
      {imp.aviso && (
        <p role="note" className="m-0 rounded-md bg-warning-soft p-3 text-caption text-warning-ink">
          {imp.aviso.mensagem}
        </p>
      )}
      <div className="flex flex-col max-md:hidden">
        <Button variante="solido" disabled={!pronta || r.a_importar === 0 || importando} onClick={aoImportar}>
          {rotuloDoBotao(imp, importando)}
        </Button>
      </div>
      <span className="text-center text-caption text-ink-muted max-md:text-left">
        <span className="md:hidden">Dá para desfazer por 24 horas</span>
        <span className="max-md:hidden">{assistente ? "Dá para desfazer por 24 horas na tela de importação de cada lista" : "Dá para desfazer por 24 horas em “Importações anteriores”"}</span>
      </span>
    </section>
  );
}

/** "Quem já é cliente (3)" (IMP-12). */
function QuemJaECliente({ imp, assistente }: { imp: Importacao; assistente: boolean }) {
  const cliente = useQueryClient();
  const escolher = useMutation({
    mutationFn: (v: "completar" | "pular") => importacao.jaCadastrados(imp.id, v),
    onSuccess: () => cliente.invalidateQueries({ queryKey: ["importacao"] }),
  });
  const atual = imp.ja_cadastrados ?? "completar";
  const opcoes = [
    { valor: "completar" as const, titulo: "Completar o cadastro", apoio: "Preenche só o que está vazio. Nada que já existe é apagado." },
    { valor: "pular" as const, titulo: "Pular essas linhas", apoio: "O cadastro atual fica como está." },
  ];
  return (
    <section className={`${cartao(assistente)} max-md:order-5`} aria-label="Quem já é cliente">
      <h2 className="m-0 text-title">Quem já é cliente ({imp.contagens.ja_cadastrados})</h2>
      {opcoes.map((o) => (
        <label key={o.valor} className={`flex cursor-pointer items-start gap-2.5 rounded-md bg-surface p-3.5 text-caption ${atual === o.valor ? "shadow-[inset_0_0_0_2px_var(--ink)]" : "shadow-[inset_0_0_0_1px_var(--line)]"}`}>
          <input type="radio" name="ja-cadastrados" className="mt-1 accent-[var(--solid)]" checked={atual === o.valor} disabled={escolher.isPending || imp.status === "importando"} onChange={() => escolher.mutate(o.valor)} />
          <span>
            {o.titulo}
            <small className="block text-ink-muted">{o.apoio}</small>
          </span>
        </label>
      ))}
      {escolher.isError && <Falha erro={escolher.error} />}
    </section>
  );
}

/** "Importações anteriores" (IMP-15) com o "Desfazer" de 24 horas. */
function ImportacoesAnteriores({ tipo, lista }: { tipo: TipoDeImportacao; lista: Importacao[] }) {
  const cliente = useQueryClient();
  const [confirmando, setConfirmando] = useState<Importacao | null>(null);
  const desfazer = useMutation({
    mutationFn: (id: number) => importacao.desfazer(id),
    onSuccess: async () => {
      setConfirmando(null);
      await Promise.all([cliente.invalidateQueries({ queryKey: ["importacao"] }), cliente.invalidateQueries({ queryKey: ["implantacao"] })]);
    },
  });
  const anteriores = lista.filter((i) => i.status === "concluida" || i.status === "desfazendo" || i.status === "desfeita");
  const unidade = tipo === "veiculos" ? ["veículo", "veículos"] : ["cliente", "clientes"];
  return (
    <section className="wl-panel flex flex-col gap-1 max-md:order-7" aria-label="Importações anteriores">
      <h2 className="m-0 mb-1 text-title">Importações anteriores</h2>
      {anteriores.length === 0 && <p className="m-0 text-caption text-ink-muted">Nenhuma importação ainda.</p>}
      {anteriores.map((i) => (
        <div key={i.id} className="flex items-start gap-3 border-b border-line py-3 text-caption last:border-b-0">
          <span className="mt-1.5 size-2.5 shrink-0 rounded-full bg-ink-muted" aria-hidden="true" />
          <span className="min-w-0 flex-1">
            <b className="font-medium [overflow-wrap:anywhere]">
              {dataCurta(i.enviada_em)} · {i.arquivo}
            </b>
            <br />
            <span className="text-ink-muted">
              {plural(i.contagens.importadas + i.contagens.desfeitas, unidade[0]!, unidade[1]!)} · {i.enviada_por.split(" ")[0]}
              {i.origem === "implantacao" ? " · na implantação" : ""}
            </span>
            {i.status === "desfeita" && i.desfeita && (
              <span className="mt-1 block text-ink-muted">
                Desfeita: {i.desfeita.frase}
              </span>
            )}
          </span>
          {i.status === "desfazendo" && <span className="text-ink-muted">desfazendo…</span>}
          {i.status === "desfeita" && <span className="text-ink-muted">desfeita</span>}
          {i.status === "concluida" && i.desfazer.pode && (
            <Button compacto variante="quieto" onClick={() => setConfirmando(i)}>
              Desfazer
            </Button>
          )}
          {i.status === "concluida" && !i.desfazer.pode && <span className="text-ink-muted">não dá mais para desfazer</span>}
        </div>
      ))}
      <Dialogo
        aberto={confirmando !== null}
        aoFechar={() => setConfirmando(null)}
        titulo="Desfazer importação"
        descricao={confirmando ? `${confirmando.arquivo}: o que esta importação criou sai do sistema. Quem já tem histórico fica.` : undefined}
        acoes={
          <>
            <Button variante="quieto" onClick={() => setConfirmando(null)}>
              Voltar
            </Button>
            <Button variante="solido" disabled={desfazer.isPending} onClick={() => confirmando && desfazer.mutate(confirmando.id)}>
              {desfazer.isPending ? "Desfazendo…" : "Desfazer importação"}
            </Button>
          </>
        }
      >
        {desfazer.isError && <Falha erro={desfazer.error} />}
      </Dialogo>
    </section>
  );
}

/**
 * Importação de veículos ou de clientes por planilha, para a tela própria (`origem` "tela") e para o assistente de implantação (`origem` "implantacao").
 * Referências: docs/telas/html/Importar-Veiculos-*, Importar-Clientes-*, Onboarding-Importar-* e Onboarding-Importar-Clientes-*.
 * Contagens, ligações de coluna, linhas, resumo e prazo do "Desfazer" vêm da API; a tela só mostra.
 * No celular os blocos viram cartões na ordem da referência (`max-md:order-*`) e a barra fixa leva Cancelar/Pular e o botão de importar.
 */
export function ImportarPlanilha({ tipo, origem, barra, aoMudar }: { tipo: TipoDeImportacao; origem: "tela" | "implantacao"; barra: { href: string; rotulo: string }; aoMudar?: (i: Importacao | null) => void }) {
  const cliente = useQueryClient();
  const meta = TIPOS_DE_IMPORTACAO.find((t) => t.tipo === tipo)!;
  const veiculos = tipo === "veiculos";
  const assistente = origem === "implantacao";
  const entrada = useRef<HTMLInputElement>(null);
  const [arrastando, setArrastando] = useState(false);
  const [recusa, setRecusa] = useState<string | null>(null);
  const [filialId, setFilialId] = useState("");
  const [outra, setOutra] = useState(false);
  // Importação concluída só segue na tela enquanto for a que a pessoa acabou de fazer; depois ela vira "Importações anteriores" e a tela volta a pedir uma planilha.
  const [recente, setRecente] = useState<number | null>(null);
  // A API não lista a planilha que falhou sem gravar nada: guardamos a que acabou de ser enviada para dizer, se ela sumir da lista, que não deu para ler.
  const [enviadaId, setEnviadaId] = useState<number | null>(null);
  const daTela = (lista: Importacao[]) => lista.filter((i) => i.id === recente || !["concluida", "desfazendo", "desfeita", "cancelada"].includes(i.status));

  const consulta = useQuery({
    queryKey: ["importacao", "lista", tipo],
    queryFn: async () => {
      const lista = await importacao.listar(tipo);
      aoMudar?.(atualDoTipo(lista, tipo));
      return lista;
    },
    refetchInterval: (q) => (q.state.data?.some(emAndamento) ? 3_000 : false),
  });
  const lista = consulta.data ?? [];
  const atual = atualDoTipo(daTela(lista), tipo);
  const sumiuDaLista = enviadaId !== null && consulta.isSuccess && !lista.some((i) => i.id === enviadaId);
  const leitura = useQuery({ queryKey: ["importacao", "obter", enviadaId], queryFn: () => importacao.obter(enviadaId ?? 0), enabled: sumiuDaLista });
  const naoDeuParaLer = sumiuDaLista && !atual && leitura.data?.status === "falhou";
  const preparo = useQuery({ queryKey: ["importacao", "preparo"], queryFn: () => importacao.preparo(), enabled: veiculos });
  const semFilial = veiculos && preparo.data?.pode_importar === false;

  const atualizar = () => Promise.all([cliente.invalidateQueries({ queryKey: ["importacao"] }), cliente.invalidateQueries({ queryKey: ["implantacao"] })]);
  const enviar = useMutation({
    mutationFn: (arquivo: File) => importacao.enviar({ tipo, arquivo, origem, filial_id: veiculos && filialId ? Number(filialId) : undefined }),
    onSuccess: async (nova) => {
      setOutra(false);
      setEnviadaId(nova.id);
      await atualizar();
    },
  });
  const erroDaFilial = enviar.error instanceof ErroApi ? enviar.error.campos?.filial_id : undefined;
  const importar = useMutation({
    mutationFn: () => importacao.importar(atual?.id ?? 0),
    onSuccess: async () => {
      setRecente(atual?.id ?? null);
      await atualizar();
    },
  });
  // O id vai como variável do clique: "Trocar" cancela sempre a importação do cartão em que foi apertado, nunca uma que ficou na memória.
  // 409 aqui quer dizer que ela já não está mais para conferir (cancelada em outra aba, por exemplo): a tela só recarrega e volta ao envio.
  const cancelar = useMutation({
    mutationFn: (id: number) => importacao.cancelar(id),
    onSuccess: atualizar,
    onError: async (e) => {
      if (e instanceof ErroApi && e.status === 409) await atualizar();
    },
  });
  const { reset: limparCancelar } = cancelar;
  const falhaAoCancelar = cancelar.isError && !(cancelar.error instanceof ErroApi && cancelar.error.status === 409) ? cancelar.error : null;
  // Erro de uma troca anterior não pode ficar na tela da próxima planilha.
  useEffect(() => {
    limparCancelar();
  }, [atual?.id, limparCancelar]);

  function escolher(arquivo: File | undefined) {
    if (!arquivo) return;
    setRecusa(null);
    if (!/\.(xlsx|csv)$/i.test(arquivo.name)) return setRecusa("Envie uma planilha .xlsx ou .csv.");
    if (arquivo.size > TAMANHO_MAXIMO_DA_PLANILHA) return setRecusa("A planilha pode ter até 5 MB. Divida em partes menores.");
    enviar.mutate(arquivo);
  }

  const emConferencia = Boolean(atual && (atual.status === "validada" || atual.status === "concluida"));
  const conferindo = atual && (atual.status === "validando" || atual.status === "importando" || atual.status === "desfazendo");
  const mostrandoEnvio = !atual || atual.status === "falhou" || atual.status === "desfeita" || outra;
  const colunas = COLUNAS_DO_MODELO[tipo];
  const etapa = mostrandoEnvio ? 2 : atual?.status === "concluida" ? 4 : 3;
  const passos = ["Baixar o modelo", "Enviar a planilha", "Conferir", "Importar"];
  const nomeDoTipo = veiculos ? "veículos" : "clientes";
  const outro = veiculos ? { href: "/clientes/importar", frase: "Vai trazer clientes também? A planilha é outra: ", link: "Importar clientes" } : { href: "/veiculos/importar", frase: "Vai trazer veículos também? A planilha é outra: ", link: "Importar veículos" };
  const modelo = MODELO_PARA_BAIXAR[tipo];
  const pronta = atual?.status === "validada";

  const passosDaTela = (
    <ol className="m-0 hidden list-none flex-wrap gap-2 p-0 md:flex" aria-label="Etapas">
      {passos.map((p, n) => (
        <li key={p} aria-current={n + 1 === etapa ? "step" : undefined} className={`inline-flex h-9 items-center gap-2 rounded-pill pr-3.5 pl-1.5 text-caption ${n + 1 === etapa ? "bg-solid text-on-solid" : n + 1 < etapa ? "bg-surface-sunken text-ink" : "bg-surface-sunken text-ink-muted"}`}>
          <i className={`grid size-6 place-items-center rounded-full text-[12px] font-semibold not-italic ${n + 1 === etapa ? "text-on-solid" : n + 1 < etapa ? "bg-success-soft text-success-ink" : "bg-surface text-ink"}`}>{n + 1 < etapa ? "✓" : n + 1}</i>
          {p}
        </li>
      ))}
    </ol>
  );

  /** No celular a etapa 2 abre o cartão "Planilha de veículos" com o link "Baixar modelo". */
  const tituloDaPlanilha = (desktop: string) => (
    <>
      <span className="md:hidden">{`Planilha de ${nomeDoTipo}`}</span>
      <span className="max-md:hidden">{desktop}</span>
    </>
  );
  const baixarNoCelular = (
    <a href={modelo.href} download={modelo.arquivo} className="text-caption text-ink underline md:hidden">
      Baixar modelo
    </a>
  );

  const etapaModelo = (
    <Etapa titulo={`1 · Planilha modelo de ${nomeDoTipo}`} className="max-md:hidden">
      <a href={modelo.href} download={modelo.arquivo} className="wl-btn wl-btn--sm self-start bg-surface no-underline">
        <Icone de={Download} />
        Baixar modelo (.csv)
      </a>
      <div className="text-caption text-ink-muted">Obrigatórias</div>
      <div className="flex flex-wrap gap-1.5">
        {colunas.obrigatorias.map((c) => (
          <span key={c} className="inline-flex h-7 items-center rounded-pill bg-surface px-2.5 text-caption">
            {c}
          </span>
        ))}
      </div>
      <div className="text-caption text-ink-muted">Opcionais</div>
      <div className="flex flex-wrap gap-1.5">
        {colunas.opcionais.map((c) => (
          <span key={c} className="inline-flex h-7 items-center rounded-pill px-2.5 text-caption text-ink-muted shadow-[inset_0_0_0_1px_var(--line)]">
            {c}
          </span>
        ))}
      </div>
    </Etapa>
  );

  const etapaFilial = veiculos ? <FilialDosVeiculos atual={atual} filialId={filialId} aoEscolher={setFilialId} erro={erroDaFilial} /> : null;

  const etapaEnvio =
    consulta.data && mostrandoEnvio && !semFilial ? (
      <Etapa titulo={tituloDaPlanilha("2 · Enviar a planilha")} aoLado={baixarNoCelular} className="max-md:order-1">
        {naoDeuParaLer && <Falha texto="Não conseguimos ler esta planilha. Confira o arquivo e envie de novo." />}
        <div
          className={`flex h-[140px] flex-col items-center justify-center gap-2 rounded-[20px] border-[1.5px] border-dashed bg-surface-sunken text-center text-caption text-ink-muted md:bg-surface ${arrastando ? "border-ink" : "border-line"}`}
          onDragOver={(e) => {
            e.preventDefault();
            setArrastando(true);
          }}
          onDragLeave={() => setArrastando(false)}
          onDrop={(e) => {
            e.preventDefault();
            setArrastando(false);
            escolher(e.dataTransfer.files[0]);
          }}
        >
          <span>
            <strong className="text-ink">Arraste a planilha aqui</strong>
            <br />
            ou clique para escolher (.xlsx ou .csv)
          </span>
          <Button compacto variante="quieto" disabled={enviar.isPending} onClick={() => entrada.current?.click()}>
            {enviar.isPending ? "Enviando…" : "Escolher planilha"}
          </Button>
        </div>
        {recusa && (
          <p role="alert" className="m-0 text-caption text-critical-ink">
            {recusa}
          </p>
        )}
        {enviar.isError && !erroDaFilial && <Falha erro={enviar.error} />}
      </Etapa>
    ) : null;

  const etapaEnviada =
    atual && !mostrandoEnvio ? (
      <Etapa titulo={tituloDaPlanilha("2 · Planilha enviada")} aoLado={baixarNoCelular} className="max-md:order-1">
        <div className="flex items-center gap-3 rounded-md bg-surface-sunken p-3 md:bg-surface">
          <span className="grid size-10 shrink-0 place-items-center rounded-md bg-success-soft text-success-ink" aria-hidden="true">
            <Icone de={FileSpreadsheet} />
          </span>
          <span className="min-w-0 flex-1">
            <span className="block font-medium break-all">{atual.arquivo}</span>
            <span className="block text-caption text-ink-muted">
              {conferindo ? (
                "Conferindo…"
              ) : (
                <>
                  {plural(atual.contagens.linhas, "linha", "linhas")}
                  {" · "}
                  <span className="md:hidden">colunas reconhecidas</span>
                  <span className="max-md:hidden">enviada agora</span>
                </>
              )}
            </span>
          </span>
          {atual.status === "validada" && (
            <Button compacto variante="quieto" disabled={cancelar.isPending} onClick={() => cancelar.mutate(atual.id)}>
              Trocar
            </Button>
          )}
          {atual.status === "concluida" && (
            <Button compacto variante="quieto" onClick={() => setOutra(true)}>
              Enviar outra
            </Button>
          )}
        </div>
        {conferindo && (
          <p role="status" aria-busy="true" className="m-0 text-body text-ink-muted">
            {atual.status === "importando" ? "Importando as linhas prontas…" : atual.status === "desfazendo" ? "Desfazendo a importação…" : "Conferindo a planilha linha por linha…"}
          </p>
        )}
        {emConferencia && <ColunasDaPlanilha imp={atual} podeAjustar={atual.status === "validada"} />}
        {falhaAoCancelar && <Falha erro={falhaAoCancelar} />}
      </Etapa>
    ) : null;

  const conferir = atual && !mostrandoEnvio && emConferencia ? <ConferenciaDeLinhas imp={atual} podeCorrigir /> : null;
  const modelos = veiculos && atual && !mostrandoEnvio && emConferencia && (atual.tipos?.length ?? 0) > 0 && atual.status === "validada" ? <VeiculoDeCadaModelo imp={atual} /> : null;
  const quem = atual && !mostrandoEnvio && emConferencia && !veiculos && atual.contagens.ja_cadastrados > 0 ? <QuemJaECliente imp={atual} assistente={assistente} /> : null;
  const oQue = atual && !mostrandoEnvio && emConferencia ? <OQueVaiAcontecer imp={atual} assistente={assistente} aoImportar={() => importar.mutate()} importando={importar.isPending} /> : null;
  const falhaAoImportar = importar.isError ? <Falha erro={importar.error} /> : null;

  const carregando = (
    <>
      {consulta.isError && <Falha erro={consulta.error} />}
      {consulta.isPending && (
        <p className="m-0 text-caption text-ink-muted" aria-busy="true">
          Carregando as importações…
        </p>
      )}
    </>
  );

  const barraDoCelular =
    pronta && atual ? (
      <div className={`sticky z-20 flex gap-2 rounded-lg bg-surface p-3 shadow-pop md:hidden ${assistente ? "bottom-4" : "bottom-[88px]"}`}>
        <Link href={barra.href} className="wl-btn">
          {barra.rotulo}
        </Link>
        <button type="button" className="wl-btn wl-btn--solid min-w-0 flex-1" disabled={atual.resumo.a_importar === 0 || importar.isPending} onClick={() => importar.mutate()}>
          {rotuloDoBotao(atual, importar.isPending)}
        </button>
      </div>
    ) : assistente ? (
      <div className="sticky bottom-4 z-20 flex gap-2 rounded-lg bg-surface p-3 shadow-pop md:hidden">
        <Link href={barra.href} className="wl-btn wl-btn--solid min-w-0 flex-1">
          Continuar
        </Link>
      </div>
    ) : null;

  const entradaDoArquivo = <input ref={entrada} type="file" accept=".xlsx,.csv" className="sr-only" aria-label={`Planilha de ${meta.titulo.toLowerCase()}`} tabIndex={-1} onChange={(e) => escolher(e.target.files?.[0])} />;

  if (assistente)
    return (
      <div className="flex flex-col gap-4">
        <div className="flex flex-col gap-4 md:gap-5 md:rounded-[28px] md:border md:border-line md:p-6">
          <div className="flex flex-wrap items-center justify-between gap-3 max-md:hidden">
            <h2 className="m-0 text-title">{`Importar ${nomeDoTipo}`}</h2>
            {passosDaTela}
          </div>
          {carregando}
          <div className="flex flex-col gap-4 md:grid md:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] md:items-start md:gap-6">
            <div className="flex min-w-0 flex-col gap-4">
              {etapaModelo}
              {etapaFilial}
              {etapaEnvio}
              {etapaEnviada}
            </div>
            <div className="flex min-w-0 flex-col gap-4">
              {conferir}
              {modelos}
              {quem}
              {oQue}
              {falhaAoImportar}
            </div>
          </div>
          {entradaDoArquivo}
        </div>
        {barraDoCelular}
      </div>
    );

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col items-stretch gap-4 md:flex-row md:flex-wrap md:items-start md:gap-6">
        <section className="flex min-w-0 flex-col gap-4 md:wl-panel md:flex-[999_1_640px] md:gap-5" aria-label={meta.titulo}>
          {passosDaTela}
          {etapaModelo}
          {carregando}
          {etapaFilial}
          {etapaEnvio}
          {etapaEnviada}
          {conferir}
          {modelos}
          {entradaDoArquivo}
        </section>

        <aside className="flex min-w-0 flex-col gap-4 md:flex-[1_1_320px] md:gap-6">
          {quem}
          {oQue}
          {falhaAoImportar}
          <ImportacoesAnteriores tipo={tipo} lista={lista} />
          <section className="wl-panel max-md:order-8">
            <div className="text-caption text-ink-muted">
              {outro.frase}
              <Link href={outro.href} className="text-ink underline">
                {outro.link}
              </Link>
              .
            </div>
          </section>
        </aside>
      </div>
      {barraDoCelular}
    </div>
  );
}
