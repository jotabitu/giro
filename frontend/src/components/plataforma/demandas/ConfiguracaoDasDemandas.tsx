"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FolderGit2, PlugZap, Plus, RefreshCw, Tag } from "lucide-react";
import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { Aviso, Button, Icone, ProgressBar, StatusBadge, TextField } from "@/design-system";
import { demandas as api, type ConfiguracaoDasDemandas as Configuracao, type LigacaoDoGit, type TesteDoGit, type VersaoDoApp } from "@/lib/api";
import { dataDaVersao, haQuanto, percentualEntregue, progressoDaVersao, rotuloDe } from "@/lib/demandas";
import { campoDoErro, mensagemDoErro } from "@/lib/erros";
import { Confirmar, DialogoDaVersao } from "./DialogoDaVersao";
import { CHAVE_DAS_DEMANDAS, TOM_DA_VERSAO } from "./QuadroDeDemandas";

// Configurar as Demandas do Giro (PLT-26, PLT-28): as versões do app (0.5.1, 0.5.2...) e a ligação com o GitHub. As
// versões, a equipe inteira; o repositório e o token, só o dono (a API diz em `pode_configurar_github`). O token vai
// cifrado e nunca volta para a tela.

const CHAVE = [...CHAVE_DAS_DEMANDAS, "configuracao"] as const;

type Pedido = { versao: VersaoDoApp; acao: "lancar" | "cancelar" };

export function ConfiguracaoDasDemandas() {
  const cliente = useQueryClient();
  const consulta = useQuery({ queryKey: CHAVE, queryFn: () => api.configuracao() });
  const [aviso, setAviso] = useState<string | null>(null);
  const c = consulta.data;

  useEffect(() => {
    if (!aviso) return;
    const t = setTimeout(() => setAviso(null), 6000);
    return () => clearTimeout(t);
  }, [aviso]);

  const atualizar = (mensagem: string) => {
    setAviso(mensagem);
    void cliente.invalidateQueries({ queryKey: CHAVE_DAS_DEMANDAS });
  };

  return (
    <div className="flex flex-col gap-6">
      <header>
        <div className="text-[14px] text-ink-muted">
          <Link href="/demandas" className="text-ink-muted">
            Demandas do Giro
          </Link>{" "}
          / Configurar
        </div>
        <h1 className="mt-1.5 mb-0 text-title md:text-display">Configurar as demandas</h1>
        <p className="mt-1.5 mb-0 text-body text-ink-muted">As versões do app que a equipe vai lançar e o repositório que move as demandas sozinho</p>
      </header>

      {aviso && <Aviso tom="info">{aviso}</Aviso>}
      {consulta.isError && (
        <p role="alert" className="text-body">
          {mensagemDoErro(consulta.error)}
        </p>
      )}
      {consulta.isPending && (
        <p className="text-body text-ink-muted" aria-busy="true">
          Carregando a configuração…
        </p>
      )}

      {c && (
        <>
          <VersoesDoApp c={c} aoMudar={atualizar} aoErrar={(e) => setAviso(mensagemDoErro(e))} />
          <LigacaoComOGitHub key={JSON.stringify(c.git)} c={c} aoMudar={atualizar} />
        </>
      )}
    </div>
  );
}

// --- Versões do app (PLT-26) ---

function VersoesDoApp({ c, aoMudar, aoErrar }: { c: Configuracao; aoMudar: (m: string) => void; aoErrar: (e: unknown) => void }) {
  const [dialogo, setDialogo] = useState<{ versao: VersaoDoApp | null } | null>(null);
  const [pedido, setPedido] = useState<Pedido | null>(null);
  const atual = c.versoes.find((v) => v.status === "em_desenvolvimento");
  const outras = c.versoes.filter((v) => v !== atual);

  const acao = useMutation({
    mutationFn: ({ id, acao }: { id: number; acao: "iniciar" | "lancar" | "cancelar" }) => api.acaoDaVersao(id, acao),
    onSuccess: (r) => {
      setPedido(null);
      aoMudar(r.mensagem);
    },
    onError: (e) => {
      setPedido(null);
      aoErrar(e);
    },
  });

  return (
    <section className="wl-panel">
      <div className="mb-5 flex flex-wrap items-start gap-x-6 gap-y-3">
        <div className="min-w-0 flex-[1_1_320px]">
          <h2 className="wl-panel__title">Versões do app</h2>
          <p className="wl-panel__sub">Cada demanda entra numa versão. Uma fica em desenvolvimento por vez; ao lançar, o que não foi entregue volta ao backlog.</p>
        </div>
        <Button variante="solido" icone={<Icone de={Plus} />} onClick={() => setDialogo({ versao: null })}>
          Nova versão
        </Button>
      </div>
      <div className="flex flex-col gap-4">
        {atual ? (
          <div className="flex flex-col gap-3 rounded-lg bg-surface-sunken p-4 md:p-5">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
              <Icone de={Tag} />
              <span className="font-mono text-[24px] leading-[30px] font-semibold">{atual.numero}</span>
              <StatusBadge tom="info" ponto>
                Em desenvolvimento
              </StatusBadge>
              <span className="flex-1" />
              <AcoesDaVersao v={atual} ocupado={acao.isPending} aoEditar={() => setDialogo({ versao: atual })} aoIniciar={() => acao.mutate({ id: atual.id, acao: "iniciar" })} aoPedir={setPedido} />
            </div>
            {atual.objetivo && <p className="m-0 text-body">{atual.objetivo}</p>}
            <span className="text-caption text-ink-muted">{[dataDaVersao(atual), progressoDaVersao(atual.totais)].filter(Boolean).join(" · ")}</span>
            {atual.totais.demandas > 0 && <ProgressBar rotulo={`Progresso da versão ${atual.numero}`} valor={percentualEntregue(atual.totais)} />}
          </div>
        ) : (
          <p className="m-0 rounded-lg bg-surface-sunken p-4 text-body text-ink-muted">Nenhuma versão em desenvolvimento. Crie uma versão e comece o desenvolvimento dela.</p>
        )}

        {outras.length > 0 && (
          <ul className="m-0 flex list-none flex-col p-0">
            {outras.map((v) => (
              <li key={v.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-line py-3 last:border-b-0">
                <span className={`w-[84px] font-mono text-[16px] font-semibold ${v.status === "cancelada" ? "text-ink-muted line-through" : ""}`}>{v.numero}</span>
                <StatusBadge compacto tom={TOM_DA_VERSAO[v.status]}>
                  {rotuloDe(c.status_versao, v.status)}
                </StatusBadge>
                <span className="min-w-0 flex-1 basis-[200px] text-body">
                  {v.objetivo || <span className="text-ink-muted">Sem descrição</span>}
                  <span className="block text-caption text-ink-muted">{[dataDaVersao(v), v.status === "cancelada" ? "" : progressoDaVersao(v.totais)].filter(Boolean).join(" · ")}</span>
                </span>
                <AcoesDaVersao v={v} ocupado={acao.isPending} aoEditar={() => setDialogo({ versao: v })} aoIniciar={() => acao.mutate({ id: v.id, acao: "iniciar" })} aoPedir={setPedido} />
              </li>
            ))}
          </ul>
        )}
      </div>

      {dialogo && (
        <DialogoDaVersao
          versao={dialogo.versao}
          sugestao={c.proxima_versao}
          aoFechar={() => setDialogo(null)}
          aoSalvar={(m) => {
            setDialogo(null);
            aoMudar(m);
          }}
        />
      )}
      {pedido && (
        <Confirmar
          titulo={pedido.acao === "lancar" ? `Lançar a versão ${pedido.versao.numero}?` : `Cancelar a versão ${pedido.versao.numero}?`}
          rotulo={pedido.acao === "lancar" ? "Lançar versão" : "Cancelar versão"}
          critico={pedido.acao === "cancelar"}
          ocupado={acao.isPending}
          aoFechar={() => setPedido(null)}
          aoConfirmar={() => acao.mutate({ id: pedido.versao.id, acao: pedido.acao })}
        >
          {pedido.acao === "lancar" ? "A versão fica como lançada hoje. As demandas que não foram entregues voltam ao backlog." : "As demandas desta versão voltam ao backlog e o número fica livre."}
        </Confirmar>
      )}
    </section>
  );
}

function AcoesDaVersao({ v, ocupado, aoEditar, aoIniciar, aoPedir }: { v: VersaoDoApp; ocupado: boolean; aoEditar: () => void; aoIniciar: () => void; aoPedir: (p: Pedido) => void }) {
  if (!v.acoes.editar && !v.acoes.iniciar && !v.acoes.lancar && !v.acoes.cancelar) return null;
  return (
    <span className="flex flex-wrap gap-2">
      {v.acoes.editar && (
        <Button compacto variante="quieto" onClick={aoEditar}>
          Editar
        </Button>
      )}
      {v.acoes.cancelar && (
        <Button compacto variante="quieto" onClick={() => aoPedir({ versao: v, acao: "cancelar" })}>
          Cancelar
        </Button>
      )}
      {v.acoes.iniciar && (
        <Button compacto variante="solido" disabled={ocupado} onClick={aoIniciar}>
          Começar desenvolvimento
        </Button>
      )}
      {v.acoes.lancar && (
        <Button compacto variante="solido" onClick={() => aoPedir({ versao: v, acao: "lancar" })}>
          Lançar versão
        </Button>
      )}
    </span>
  );
}

// --- GitHub (PLT-28) ---

const TEXTO_DO_TOKEN: Record<string, string> = {
  tela: "Há um token salvo. Deixe vazio para manter o mesmo.",
  ambiente: "Usando o token do servidor (GIRO_GITHUB_TOKEN). Um token salvo aqui vale no lugar dele.",
  "": "Sem token, o GitHub deixa 60 consultas por hora e a leitura automática fica a cada 10 min. Use um token fine-grained só de leitura, com Contents e Pull requests.",
};

function LigacaoComOGitHub({ c, aoMudar }: { c: Configuracao; aoMudar: (m: string) => void }) {
  const pode = c.pode_configurar_github;
  const [f, setF] = useState<Pick<LigacaoDoGit, "repositorio" | "branch_base" | "branch_entrega">>({ repositorio: c.git.repositorio, branch_base: c.git.branch_base, branch_entrega: c.git.branch_entrega });
  const [token, setToken] = useState("");
  const [teste, setTeste] = useState<TesteDoGit | null>(null);
  const [agora] = useState(() => new Date());

  const salvar = useMutation({
    mutationFn: (corpo: Parameters<typeof api.salvarGit>[0]) => api.salvarGit(corpo),
    onSuccess: (r) => {
      setToken("");
      setTeste(null);
      aoMudar(r.mensagem);
    },
  });
  const testar = useMutation({ mutationFn: () => api.testarGit(), onSuccess: setTeste });
  const sincronizar = useMutation({ mutationFn: () => api.sincronizar(), onSuccess: (r) => aoMudar(r.mensagem), onError: (e) => aoMudar(mensagemDoErro(e)) });

  const enviar = (e: FormEvent) => {
    e.preventDefault();
    salvar.mutate({ ...f, ...(token.trim() ? { token: token.trim() } : {}) });
  };
  const erro = salvar.error;
  const geral = erro && !["repositorio", "branch_base", "branch_entrega", "token"].some((campo) => campoDoErro(erro, campo)) ? mensagemDoErro(erro) : null;
  const estado = c.estado;

  return (
    <section id="github" className="wl-panel scroll-mt-6">
      <div className="wl-panel__head">
        <div>
          <h2 className="wl-panel__title flex items-center gap-2">
            <Icone de={FolderGit2} /> GitHub
          </h2>
          <p className="wl-panel__sub">O Giro só lê o repositório. Nada é escrito no GitHub.</p>
        </div>
        {estado.ligada ? (
          <StatusBadge tom={estado.erro ? "critico" : "sucesso"} ponto>
            {estado.erro ? "Última leitura com erro" : "Ligado"}
          </StatusBadge>
        ) : (
          <StatusBadge tom="superficie">Desligado</StatusBadge>
        )}
      </div>

      <div className="flex flex-wrap items-start gap-6">
        <form className="flex min-w-0 flex-[999_1_420px] flex-col gap-4" onSubmit={enviar} noValidate>
          {!pode && <Aviso tom="info">Só o dono da plataforma muda o repositório e o token. Você pode testar a ligação.</Aviso>}
          {geral && (
            <p role="alert" className="m-0 text-body text-critical-ink">
              {geral}
            </p>
          )}
          <TextField cheio mono rotulo="Repositório" placeholder="dono/nome" value={f.repositorio} disabled={!pode} onChange={(e) => setF({ ...f, repositorio: e.target.value })} dica="Escreva dono/nome ou cole o endereço do GitHub. Vazio desliga." erro={campoDoErro(erro, "repositorio")} />
          <div className="grid gap-4 md:grid-cols-2">
            <TextField cheio mono rotulo="Branch de trabalho" value={f.branch_base} disabled={!pode} onChange={(e) => setF({ ...f, branch_base: e.target.value })} dica="De onde as branches das demandas saem." erro={campoDoErro(erro, "branch_base")} />
            <TextField cheio mono rotulo="Branch de entrega" value={f.branch_entrega} disabled={!pode} onChange={(e) => setF({ ...f, branch_entrega: e.target.value })} dica="O merge que chega aqui entrega a demanda." erro={campoDoErro(erro, "branch_entrega")} />
          </div>
          <TextField
            cheio
            mono
            rotulo="Token de acesso"
            type="password"
            autoComplete="off"
            placeholder={c.git.token_de === "tela" ? "••••••••••••" : "github_pat_..."}
            value={token}
            disabled={!pode}
            onChange={(e) => setToken(e.target.value)}
            dica={TEXTO_DO_TOKEN[c.git.token_de] ?? TEXTO_DO_TOKEN[""]}
            erro={campoDoErro(erro, "token")}
          />
          {pode && (
            <div className="flex flex-wrap items-center gap-2">
              <Button variante="solido" type="submit" disabled={salvar.isPending}>
                Salvar
              </Button>
              <Button type="button" icone={<Icone de={PlugZap} />} disabled={testar.isPending || !estado.ligada} onClick={() => testar.mutate()}>
                Testar ligação
              </Button>
              {estado.ligada && (
                <Button type="button" variante="quieto" icone={<Icone de={RefreshCw} className={sincronizar.isPending ? "animate-spin" : undefined} />} disabled={sincronizar.isPending} onClick={() => sincronizar.mutate()}>
                  Sincronizar agora
                </Button>
              )}
              {c.git.token_de === "tela" && (
                <Button type="button" variante="quieto" disabled={salvar.isPending} onClick={() => salvar.mutate({ token: "" })}>
                  Tirar o token salvo
                </Button>
              )}
            </div>
          )}
          {!pode && estado.ligada && (
            <div>
              <Button type="button" icone={<Icone de={PlugZap} />} disabled={testar.isPending} onClick={() => testar.mutate()}>
                Testar ligação
              </Button>
            </div>
          )}
          {testar.isError && <Aviso tom="critico">{mensagemDoErro(testar.error)}</Aviso>}
          {teste && <ResultadoDoTeste teste={teste} />}
        </form>

        <aside className="flex min-w-0 flex-[1_1_260px] flex-col gap-3 rounded-lg bg-surface-sunken p-4">
          <h3 className="m-0 text-[15px] font-semibold">Como as demandas andam sozinhas</h3>
          <ol className="m-0 flex list-decimal flex-col gap-2 pl-5 text-[14px] leading-5">
            <li>
              Crie a branch com o código no nome, como <span className="font-mono text-[13px]">feat/DEM-142-importacao</span>: vai para Em andamento.
            </li>
            <li>Abra o PR: vai para Em revisão.</li>
            <li>
              O merge chegou à <span className="font-mono text-[13px]">{c.git.branch_entrega}</span>: vai para Entregue.
            </li>
          </ol>
          <p className="m-0 text-caption text-ink-muted">
            {estado.ligada ? (estado.sincronizado_em ? `Última leitura ${haQuanto(estado.sincronizado_em, agora)}.` : "Ainda não lido.") : "Ligue o repositório para começar."}
            {estado.erro && ` Último erro: ${estado.erro}`}
            {c.git.origem === "ambiente" && estado.ligada && " Por enquanto vale o que está no ambiente do servidor; salvar aqui passa a valer o da tela."}
          </p>
        </aside>
      </div>
    </section>
  );
}

function ResultadoDoTeste({ teste }: { teste: TesteDoGit }) {
  const r = teste.repositorio;
  if (!teste.ok || !r) return <Aviso tom="critico">{teste.mensagem}</Aviso>;
  return (
    <div className="flex flex-col gap-1 rounded-md bg-success-soft p-4 text-[14px] leading-5">
      <b className="font-semibold">{teste.mensagem}</b>
      {r.descricao && <span>{r.descricao}</span>}
      <span className="text-ink-muted">
        {[r.privado ? "Privado" : "Público", `branch padrão ${r.branch_padrao}`, r.consultas_restantes !== null ? `${r.consultas_restantes} consultas restantes nesta hora` : ""].filter(Boolean).join(" · ")}
      </span>
    </div>
  );
}
