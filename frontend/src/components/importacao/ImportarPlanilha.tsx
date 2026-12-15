"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileSpreadsheet, Info, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { useRef, useState } from "react";
import { Button, Dialogo, Icone, LinhaDeLista, ListaDeLinhas, SelectField } from "@/design-system";
import { ErroApi, importacao, type Importacao, type TipoDeImportacao, type TipoVeiculo } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { dataCurta } from "@/lib/formatos";
import { atualDoTipo, COLUNAS_DO_MODELO, emAndamento, MODELO_PARA_BAIXAR, nomeDoModelo, OPCOES_DE_VEICULO, plural, TAMANHO_MAXIMO_DA_PLANILHA, TIPOS_DE_IMPORTACAO } from "@/lib/importacao";
import { ColunasDaPlanilha } from "./ColunasDaPlanilha";
import { ConferenciaDeLinhas } from "./ConferenciaDeLinhas";

function Falha({ erro }: { erro: unknown }) {
  return (
    <p role="alert" className="m-0 rounded-md bg-critical-soft p-3 text-caption text-critical-ink">
      {mensagemDoErro(erro)}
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

/** Bloco cinza das etapas, como o `.sub` das telas. */
function Etapa({ titulo, children }: { titulo?: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-3 rounded-[22px] bg-surface-sunken p-4 md:p-[18px]">
      {titulo && <h3 className="m-0 text-body font-semibold">{titulo}</h3>}
      {children}
    </div>
  );
}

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
    <Etapa>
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
function FilialDosVeiculos({ filialId, aoEscolher, erro }: { filialId: string; aoEscolher: (id: string) => void; erro?: string }) {
  const preparo = useQuery({ queryKey: ["importacao", "preparo"], queryFn: () => importacao.preparo() });
  const p = preparo.data;
  if (!p) return null;
  if (!p.pode_importar && p.motivo)
    return (
      <p role="alert" className="m-0 flex items-start gap-3 rounded-md bg-warning-soft p-3 text-caption text-warning-ink">
        <Icone de={TriangleAlert} />
        <span>{p.motivo}</span>
      </p>
    );
  if (p.pede_filial)
    return (
      <Etapa>
        <SelectField
          cheio
          rotulo="Filial dos veículos"
          vazio="Escolha a filial"
          opcoes={p.filiais.map((f) => ({ valor: String(f.id), rotulo: f.nome }))}
          value={filialId}
          onChange={(e) => aoEscolher(e.target.value)}
          dica="Todos os veículos da planilha entram nela. Para outra filial, envie outra planilha."
          erro={erro}
        />
      </Etapa>
    );
  return p.filial ? <Nota>{`Os veículos entram na ${p.filial.nome}.`}</Nota> : null;
}

/** "O que vai acontecer" (IMP-14): as frases e o número do botão vêm de `resumo` da API. */
function OQueVaiAcontecer({ imp, aoImportar, importando }: { imp: Importacao; aoImportar: () => void; importando: boolean }) {
  const r = imp.resumo;
  const veiculos = imp.tipo === "veiculos";
  const itens: { tom: string; texto: React.ReactNode }[] = [];
  if (veiculos) {
    itens.push({ tom: "bg-warning", texto: <><b>{plural(r.novos, "veículo", "veículos")}</b> entram como Indisponível “sem preço”. Você liga os planos de cada um na ficha</> });
  } else {
    itens.push({ tom: "bg-warning", texto: <><b>{plural(r.novos, "cliente novo", "clientes novos")}</b> entram com o cadastro incompleto: as fotos dos documentos e o consentimento se completam na ficha</> });
    if (r.ja_cadastrados > 0)
      itens.push({ tom: "bg-ink-muted", texto: imp.ja_cadastrados === "pular" ? <><b>{r.ja_cadastrados} já cadastrados</b> ficam como estão</> : <><b>{r.ja_cadastrados} já cadastrados</b> têm o cadastro completado (pelo CPF)</> });
    if (r.cnh_vencida > 0) itens.push({ tom: "bg-warning", texto: <><b>{r.cnh_vencida} com CNH vencida</b> entra com aviso; com a CNH vencida há mais de 30 dias, não retira veículo até atualizar</> });
  }
  if (r.com_erro > 0) itens.push({ tom: "bg-critical", texto: <><b>{plural(r.com_erro, "linha com erro", "linhas com erro")}</b> {r.com_erro === 1 ? "fica" : "ficam"} de fora até você corrigir</> });
  if (veiculos && r.frota_antes !== null && r.frota_depois !== null)
    itens.push({ tom: "bg-ink-muted", texto: <>Frota passa de {r.frota_antes} para <b>{r.frota_depois}</b>{r.limite !== null ? ` de ${r.limite} veículos do plano` : " veículos"}</> });
  if (veiculos && r.acima_do_limite > 0) itens.push({ tom: "bg-warning", texto: <><b>{plural(r.acima_do_limite, "veículo", "veículos")}</b> ficam acima do limite do plano</> });
  if (!veiculos) itens.push({ tom: "bg-ink-muted", texto: <>Ninguém recebe mensagem agora</> });

  const pronta = imp.status === "validada" || imp.status === "concluida";
  return (
    <section className="wl-panel flex flex-col gap-1" aria-label="O que vai acontecer">
      <h2 className="m-0 mb-1 text-title">4 · O que vai acontecer</h2>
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
      <Button variante="solido" disabled={!pronta || r.a_importar === 0 || importando} onClick={aoImportar}>
        {importando ? "Importando…" : `Importar ${plural(r.a_importar, veiculos ? "veículo" : "cliente", veiculos ? "veículos" : "clientes")}`}
      </Button>
      <span className="text-center text-caption text-ink-muted">Dá para desfazer por 24 horas em “Importações anteriores”</span>
    </section>
  );
}

/** "Quem já é cliente (3)" (IMP-12). */
function QuemJaECliente({ imp }: { imp: Importacao }) {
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
    <section className="wl-panel flex flex-col gap-3" aria-label="Quem já é cliente">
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
    <section className="wl-panel flex flex-col gap-1" aria-label="Importações anteriores">
      <h2 className="m-0 mb-1 text-title">Importações anteriores</h2>
      {anteriores.length === 0 && <p className="m-0 text-caption text-ink-muted">Nenhuma importação ainda.</p>}
      {anteriores.map((i) => (
        <div key={i.id} className="flex items-start gap-3 border-b border-line py-3 text-caption last:border-b-0">
          <span className="mt-1.5 size-2.5 shrink-0 rounded-full bg-ink-muted" aria-hidden="true" />
          <span className="min-w-0 flex-1">
            <b className="font-medium break-all">
              {dataCurta(i.enviada_em)} · {i.arquivo}
            </b>
            <br />
            <span className="text-ink-muted">
              {plural(i.contagens.importadas + i.contagens.desfeitas, unidade[0]!, unidade[1]!)} · {i.enviada_por.split(" ")[0]}
              {i.origem === "implantacao" ? " · na implantação" : ""}
            </span>
            {i.status === "desfeita" && i.desfeita && (
              <span className="mt-1 block text-ink-muted">
                Desfeita: {plural(i.desfeita.sairam, "saiu", "saíram")}. {i.desfeita.mensagem}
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
 * Importação de veículos ou de clientes por planilha, para a tela própria e para o assistente de implantação.
 * Referências: docs/telas/html/Importar-Veiculos-*, Importar-Clientes-*, Onboarding-Importar-* e Onboarding-Importar-Clientes-*.
 * Contagens, ligações de coluna, linhas, resumo e prazo do "Desfazer" vêm da API; a tela só mostra.
 */
export function ImportarPlanilha({ tipo, origem, aoMudar }: { tipo: TipoDeImportacao; origem: "tela" | "implantacao"; aoMudar?: (i: Importacao | null) => void }) {
  const cliente = useQueryClient();
  const meta = TIPOS_DE_IMPORTACAO.find((t) => t.tipo === tipo)!;
  const veiculos = tipo === "veiculos";
  const entrada = useRef<HTMLInputElement>(null);
  const [arrastando, setArrastando] = useState(false);
  const [recusa, setRecusa] = useState<string | null>(null);
  const [filialId, setFilialId] = useState("");
  const [outra, setOutra] = useState(false);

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
  const atual = atualDoTipo(lista, tipo);
  const preparo = useQuery({ queryKey: ["importacao", "preparo"], queryFn: () => importacao.preparo(), enabled: veiculos });
  const semFilial = veiculos && preparo.data?.pode_importar === false;

  const atualizar = () => Promise.all([cliente.invalidateQueries({ queryKey: ["importacao"] }), cliente.invalidateQueries({ queryKey: ["implantacao"] })]);
  const enviar = useMutation({
    mutationFn: (arquivo: File) => importacao.enviar({ tipo, arquivo, origem, filial_id: veiculos && filialId ? Number(filialId) : undefined }),
    onSuccess: async () => {
      setOutra(false);
      await atualizar();
    },
  });
  const erroDaFilial = enviar.error instanceof ErroApi ? enviar.error.campos?.filial_id : undefined;
  const importar = useMutation({ mutationFn: () => importacao.importar(atual?.id ?? 0), onSuccess: atualizar });
  const cancelar = useMutation({ mutationFn: () => importacao.cancelar(atual?.id ?? 0), onSuccess: atualizar });

  function escolher(arquivo: File | undefined) {
    if (!arquivo) return;
    setRecusa(null);
    if (!/\.(xlsx|csv)$/i.test(arquivo.name)) return setRecusa("Envie uma planilha .xlsx ou .csv.");
    if (arquivo.size > TAMANHO_MAXIMO_DA_PLANILHA) return setRecusa("A planilha pode ter até 5 MB. Divida em partes menores.");
    enviar.mutate(arquivo);
  }

  const emConferencia = atual && (atual.status === "validada" || atual.status === "concluida");
  const conferindo = atual && (atual.status === "validando" || atual.status === "importando" || atual.status === "desfazendo");
  const mostrandoEnvio = !atual || atual.status === "falhou" || atual.status === "desfeita" || outra;
  const colunas = COLUNAS_DO_MODELO[tipo];
  const etapa = mostrandoEnvio ? 2 : atual?.status === "concluida" ? 4 : 3;
  const passos = ["Baixar o modelo", "Enviar a planilha", "Conferir", "Importar"];
  const outro = veiculos ? { href: "/clientes/importar", frase: "Vai trazer clientes também? A planilha é outra: ", link: "Importar clientes" } : { href: "/veiculos/importar", frase: "Vai trazer veículos também? A planilha é outra: ", link: "Importar veículos" };

  return (
    <div className="flex flex-wrap items-start gap-6">
      <section className="wl-panel flex min-w-0 flex-[999_1_640px] flex-col gap-5" aria-label={meta.titulo}>
        <ol className="m-0 hidden list-none flex-wrap gap-2 p-0 md:flex" aria-label="Etapas">
          {passos.map((p, n) => (
            <li key={p} aria-current={n + 1 === etapa ? "step" : undefined} className={`inline-flex h-9 items-center gap-2 rounded-pill pr-3.5 pl-1.5 text-caption ${n + 1 === etapa ? "bg-solid text-on-solid" : n + 1 < etapa ? "bg-surface-sunken text-ink" : "bg-surface-sunken text-ink-muted"}`}>
              <i className={`grid size-6 place-items-center rounded-full text-[12px] font-semibold not-italic ${n + 1 === etapa ? "bg-brand text-on-brand" : n + 1 < etapa ? "bg-success-soft text-success-ink" : "bg-surface text-ink"}`}>{n + 1 < etapa ? "✓" : n + 1}</i>
              {p}
            </li>
          ))}
        </ol>

        <Etapa titulo={`1 · Planilha modelo de ${veiculos ? "veículos" : "clientes"}`}>
          <a href={MODELO_PARA_BAIXAR[tipo].href} download={MODELO_PARA_BAIXAR[tipo].arquivo} className="wl-btn wl-btn--sm self-start bg-surface no-underline">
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

        {consulta.isError && <Falha erro={consulta.error} />}
        {consulta.isPending && (
          <p className="m-0 text-caption text-ink-muted" aria-busy="true">
            Carregando as importações…
          </p>
        )}

        {consulta.data && mostrandoEnvio && (
          <>
            {veiculos && <FilialDosVeiculos filialId={filialId} aoEscolher={setFilialId} erro={erroDaFilial} />}
            {atual?.status === "falhou" && <Falha erro={new Error("Não conseguimos ler esta planilha. Confira o arquivo e envie de novo.")} />}
            {!semFilial && (
              <Etapa titulo="2 · Enviar a planilha">
                <div
                  className={`flex h-[140px] flex-col items-center justify-center gap-2 rounded-[20px] border-[1.5px] border-dashed bg-surface text-center text-caption text-ink-muted ${arrastando ? "border-ink" : "border-line"}`}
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
            )}
          </>
        )}
        <input ref={entrada} type="file" accept=".xlsx,.csv" className="sr-only" aria-label={`Planilha de ${meta.titulo.toLowerCase()}`} tabIndex={-1} onChange={(e) => escolher(e.target.files?.[0])} />

        {atual && !mostrandoEnvio && (
          <>
            <Etapa titulo="2 · Planilha enviada">
              <div className="flex items-center gap-3 rounded-md bg-surface p-3">
                <span className="grid size-10 shrink-0 place-items-center rounded-md bg-success-soft text-success-ink" aria-hidden="true">
                  <Icone de={FileSpreadsheet} />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block font-medium break-all">{atual.arquivo}</span>
                  <span className="block text-caption text-ink-muted">{conferindo ? "Conferindo…" : `${plural(atual.contagens.linhas, "linha", "linhas")}${atual.enviada_em ? " · enviada agora" : ""}`}</span>
                </span>
                {atual.status === "validada" && (
                  <Button compacto variante="quieto" disabled={cancelar.isPending} onClick={() => cancelar.mutate()}>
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
              {veiculos && atual.filial_padrao && <Nota>{`Os veículos entram na ${atual.filial_padrao.nome}.`}</Nota>}
              {emConferencia && <ColunasDaPlanilha imp={atual} podeAjustar={atual.status === "validada"} />}
              {cancelar.isError && <Falha erro={cancelar.error} />}
            </Etapa>
            {veiculos && emConferencia && (atual.tipos?.length ?? 0) > 0 && atual.status === "validada" && <VeiculoDeCadaModelo imp={atual} />}
            {emConferencia && <ConferenciaDeLinhas imp={atual} podeCorrigir />}
          </>
        )}
      </section>

      <aside className="flex min-w-0 flex-[1_1_320px] flex-col gap-6">
        {atual && !mostrandoEnvio && emConferencia && !veiculos && atual.contagens.ja_cadastrados > 0 && <QuemJaECliente imp={atual} />}
        {atual && !mostrandoEnvio && emConferencia && <OQueVaiAcontecer imp={atual} aoImportar={() => importar.mutate()} importando={importar.isPending} />}
        {importar.isError && <Falha erro={importar.error} />}
        <ImportacoesAnteriores tipo={tipo} lista={lista} />
        {origem === "tela" && (
          <section className="wl-panel">
            <div className="text-caption text-ink-muted">
              {outro.frase}
              <Link href={outro.href} className="text-ink underline">
                {outro.link}
              </Link>
              .
            </div>
          </section>
        )}
      </aside>
    </div>
  );
}
