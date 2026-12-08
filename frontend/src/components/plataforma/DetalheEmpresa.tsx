"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Check, Circle } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Aviso, Icone, KpiGrid, KpiTile, Panel, ProgressBar, StatusBadge, type TomStatus } from "@/design-system";
import { plataforma, type DetalheDaEmpresa } from "@/lib/api";
import { limparAvisoDoDetalhe, verAvisoDoDetalhe } from "@/lib/aviso-do-detalhe";
import { mensagemDoErro } from "@/lib/erros";
import { celular, dataCompleta, dataCurta, dinheiro, mascaraCnpj } from "@/lib/formatos";
import { AcoesDaEmpresa } from "./AcoesDaEmpresa";
import { FRASE_DO_SUPORTE_BLOQUEADO, nomeDaEmpresa, tomDaSituacao } from "@/lib/painel-plataforma";

// Referência: docs/telas/html/Plat-Empresa-Detalhe-Desktop.dc.html e Plat-Empresa-Detalhe-Mobile.dc.html. Contrato: docs/api/plataforma.md, "GET empresas/{id}/".
// A tela mostra só o que a API manda: as ações vêm de `acoes` (já combinam a função com o estado da empresa), e a empresa apagada vem sem dados da pessoa.

const TOM_DA_FATURA: Record<DetalheDaEmpresa["faturas_recentes"][number]["status"], { rotulo: string; tom: TomStatus }> = {
  aberta: { rotulo: "Aberta", tom: "info" },
  paga: { rotulo: "Paga", tom: "sucesso" },
  atrasada: { rotulo: "Atrasada", tom: "critico" },
  cancelada: { rotulo: "Cancelada", tom: "neutro" },
};

const Linha = ({ rotulo, children }: { rotulo: string; children: React.ReactNode }) => (
  <div className="wl-kv">
    <span>{rotulo}</span>
    <span>{children}</span>
  </div>
);

function Implantacao({ e }: { e: NonNullable<DetalheDaEmpresa["implantacao"]> }) {
  return (
    <Panel titulo="Implantação" acao={<span className="whitespace-nowrap text-caption text-ink-muted"><span className="max-md:hidden">checklist do assistente · </span>{e.concluidos} de {e.total}</span>}>
      <ul className="m-0 flex list-none flex-col p-0">
        {e.passos.map((p) => (
          <li key={p.passo} className="flex items-center gap-3 border-b border-line py-3 last:border-b-0">
            <span className={`grid size-6 shrink-0 place-items-center rounded-full ${p.concluido_em ? "bg-solid text-on-solid" : "bg-surface-sunken text-ink-muted"}`}>
              <Icone de={p.concluido_em ? Check : Circle} className="size-3.5" />
            </span>
            <span className="min-w-0 flex-1 text-body">{p.rotulo}</span>
            <span className="text-caption text-ink-muted">{"observacao" in p && typeof p.observacao === "string" && p.observacao ? p.observacao : p.concluido_em ? dataCurta(p.concluido_em) : "pendente"}</span>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

function Uso({ e }: { e: NonNullable<DetalheDaEmpresa["uso"]> }) {
  const itens = [
    { rotulo: "Veículos", u: e.veiculos },
    { rotulo: "Filiais", u: e.filiais },
    { rotulo: "Usuários", u: e.usuarios },
  ];
  return (
    <div className="flex flex-col gap-4">
      {itens.map(({ rotulo, u }) => (
        <div key={rotulo} className="flex flex-col gap-1.5">
          <div className="flex justify-between text-body">
            <span>{rotulo}</span>
            <span className="text-ink-muted">{u.limite === null ? `${u.usado} · sem limite` : `${u.usado} de ${u.limite}`}</span>
          </div>
          {u.limite !== null && <ProgressBar rotulo={`${rotulo} usados`} valor={u.limite > 0 ? (u.usado / u.limite) * 100 : 0} />}
          {u.aviso && <span className="text-caption text-warning-ink">Perto do limite do plano</span>}
        </div>
      ))}
    </div>
  );
}

export function DetalheEmpresa({ id }: { id: number }) {
  const cliente = useQueryClient();
  const consulta = useQuery({ queryKey: ["plataforma", "empresa", id], queryFn: () => plataforma.empresa(id) });
  const e = consulta.data;
  // A frase da ação que acabou de rodar ("Teste estendido até 28 out.") aparece uma vez; o Reativar roda aqui mesmo.
  const [frase, setFrase] = useState<string | null>(verAvisoDoDetalhe);
  useEffect(() => limparAvisoDoDetalhe(), []);

  const voltar = (
    <Link href="/empresas" className="text-caption text-ink-muted no-underline md:text-body">
      Empresas
    </Link>
  );
  if (consulta.isError) {
    return (
      <div className="flex flex-col gap-4">
        {voltar}
        <p role="alert" className="rounded-lg bg-critical-soft p-4 text-body text-critical-ink">
          {mensagemDoErro(consulta.error)}
        </p>
      </div>
    );
  }
  if (!e) {
    return (
      <div className="flex flex-col gap-4">
        {voltar}
        <p className="text-body text-ink-muted" aria-busy="true">
          Carregando a empresa…
        </p>
      </div>
    );
  }

  const nome = nomeDaEmpresa(e);
  const teste = e.teste.dias_restantes !== null ? e.teste : null;
  const indicadores = [teste, e.implantacao, true].filter(Boolean).length;

  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-center gap-3">
        <Link href="/empresas" aria-label="Voltar" className="wl-icon-btn wl-icon-btn--sm size-11 md:hidden">
          <Icone de={ArrowLeft} />
        </Link>
        <div className="hidden md:block">{voltar}</div>
      </div>

      <header className="flex flex-wrap items-center gap-x-4 gap-y-3">
        <span aria-hidden="true" className="grid size-9 shrink-0 place-items-center rounded-[10px] bg-solid text-caption font-bold text-on-solid">
          {e.nome_exibicao ? e.nome_exibicao.slice(0, 2).toUpperCase() : "—"}
        </span>
        <div className="min-w-[200px] flex-1">
          <h1 className="text-title md:text-display">{nome}</h1>
          <div className="mt-1.5 flex flex-wrap items-center gap-2">
            {e.plano && (
              <StatusBadge tom="solido" compacto>
                {e.plano.nome}
              </StatusBadge>
            )}
            <StatusBadge tom={tomDaSituacao(e.situacao.tom)} compacto>
              {e.situacao.rotulo}
            </StatusBadge>
            <span className="text-caption text-ink-muted">
              {e.cidade}, {e.uf}
            </span>
            {e.ja_foi_cliente && (
              <StatusBadge tom="neutro" compacto>
                Já foi cliente{e.ja_foi_cliente.apagada_em ? ` · dados apagados em ${dataCompleta(e.ja_foi_cliente.apagada_em)}` : ""}
              </StatusBadge>
            )}
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2 max-md:basis-full">
          <AcoesDaEmpresa
            e={e}
            aoConcluir={(nova, texto) => {
              cliente.setQueryData(["plataforma", "empresa", id], nova);
              void cliente.invalidateQueries({ queryKey: ["plataforma", "empresas"] });
              setFrase(texto);
            }}
          />
        </div>
      </header>

      {frase && (
        <div role="status">
          <Aviso tom="info">{frase}</Aviso>
        </div>
      )}
      {e.suspensao?.rotulo && (
        <Aviso tom="critico">
          {e.suspensao.rotulo}
          {e.suspensao.desde ? ` · desde ${dataCompleta(e.suspensao.desde)}` : ""}
        </Aviso>
      )}
      {!e.acoes.reativar && e.reativar_recusa && <Aviso tom="info">{e.reativar_recusa}</Aviso>}

      {!e.acoes.entrar_como_suporte && e.suporte_bloqueado && <Aviso tom="info">{FRASE_DO_SUPORTE_BLOQUEADO}.</Aviso>}

      <KpiGrid colunas={indicadores}>
        {teste && <KpiTile destaque rotulo="Teste grátis" valor={`${teste.dias_restantes} ${teste.dias_restantes === 1 ? "dia" : "dias"}`} contexto={teste.fim ? `termina em ${dataCurta(teste.fim)}` : undefined} />}
        {e.implantacao && <KpiTile rotulo="Implantação" valor={`${e.implantacao.concluidos} de ${e.implantacao.total}`} contexto="passos concluídos" />}
        <KpiTile rotulo="Locações" valor={String(e.locacoes_total)} contexto={e.locacoes_total === 0 ? "ainda não fez a 1ª" : undefined} />
      </KpiGrid>

      <div className="flex flex-wrap items-start gap-6">
        <div className="flex min-w-0 flex-[1_1_480px] flex-col gap-6">
          {e.implantacao && <Implantacao e={e.implantacao} />}
          <Panel titulo="Auditoria" acao={<Link href={`/auditoria?empresa=${e.id}`}>Ver auditoria</Link>}>
            <p className="m-0 text-body text-ink-muted">Acessos de suporte e mudanças desta empresa.</p>
          </Panel>
        </div>
        <div className="flex min-w-0 flex-[1_1_380px] flex-col gap-6">
          <Panel titulo="Dados da empresa">
            <div>
              {e.responsavel && <Linha rotulo="Responsável">{e.responsavel.nome}</Linha>}
              {e.responsavel && <Linha rotulo="E-mail">{e.responsavel.email}</Linha>}
              {e.responsavel && <Linha rotulo="Telefone">{e.responsavel.telefone ? celular(e.responsavel.telefone) : "—"}</Linha>}
              {e.cnpj && (
                <Linha rotulo="CNPJ">
                  <span className="wl-mono">{mascaraCnpj(e.cnpj)}</span>
                </Linha>
              )}
              {!e.apagada && <Linha rotulo="Endereço">{e.endereco_acesso}</Linha>}
              {e.cliente_desde && <Linha rotulo="Cliente desde">{dataCompleta(e.cliente_desde)}</Linha>}
            </div>
          </Panel>
          {e.uso && (
            <Panel titulo="Uso do plano" acao={e.plano && <StatusBadge compacto>{e.plano.nome}</StatusBadge>}>
              <Uso e={e.uso} />
            </Panel>
          )}
          <Panel titulo="Faturas">
            {e.faturas_recentes.length === 0 ? (
              <p className="m-0 text-body text-ink-muted">Nenhuma fatura ainda.</p>
            ) : (
              <ul aria-label="Faturas recentes" className="m-0 flex list-none flex-col p-0">
                {e.faturas_recentes.map((f) => (
                  <li key={f.codigo} className="flex flex-wrap items-center gap-x-4 gap-y-1 whitespace-nowrap border-b border-line py-3 text-body last:border-b-0">
                    <span className="wl-mono">{f.codigo}</span>
                    <span>{dataCompleta(f.vencimento)}</span>
                    <span>{dinheiro(f.valor_centavos)}</span>
                    <StatusBadge tom={f.observacao ? "info" : TOM_DA_FATURA[f.status].tom} compacto>
                      {f.observacao ?? TOM_DA_FATURA[f.status].rotulo}
                    </StatusBadge>
                  </li>
                ))}
              </ul>
            )}
          </Panel>
        </div>
      </div>
    </div>
  );
}
