"use client";

import { useMutation } from "@tanstack/react-query";
import { ChevronRight, Ellipsis } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Button, Dialogo, Gaveta, Icone } from "@/design-system";
import { plataforma, type DetalheDaEmpresaL2 } from "@/lib/api";
import { nomeDaEmpresa } from "@/lib/painel-plataforma";
import { useSessaoDoPainel } from "@/lib/sessao-plataforma";
import { erroDoCampo } from "./FormularioDeAcao";
import { mensagemDoErro } from "@/lib/erros";
import { ReconfirmacaoCancelada } from "@/lib/reconfirmar-2fa";

// Botões do detalhe da empresa (Plat-Empresa-Detalhe, leva 2) e o menu de ações do celular (Plat-Empresa-Acoes-Mobile).
// Só aparece o que a API manda em `acoes` (função e estado já combinados); a tela não decide nada.

/** Reativar não tem página: é um diálogo no detalhe, com o motivo (contrato, "Reativar a suspensa"). Pede 2 etapas recentes. */
function ReativarEmpresa({ e, aoFechar, aoConcluir }: { e: DetalheDaEmpresaL2; aoFechar: () => void; aoConcluir: (nova: DetalheDaEmpresaL2) => void }) {
  const { executarComReconfirmacao } = useSessaoDoPainel();
  const [motivo, setMotivo] = useState("");
  const [semMotivo, setSemMotivo] = useState(false);
  const reativar = useMutation({
    mutationFn: () => executarComReconfirmacao(() => plataforma.reativar(e.id, { motivo: motivo.trim() })),
    onSuccess: aoConcluir,
  });
  const erroDoMotivo = semMotivo && motivo.trim() === "" ? "Escreva o motivo." : erroDoCampo(reativar.error, "motivo");
  const erroGeral = reativar.isError && !(reativar.error instanceof ReconfirmacaoCancelada) && !erroDoCampo(reativar.error, "motivo") ? mensagemDoErro(reativar.error) : null;

  return (
    <Dialogo
      aberto
      aoFechar={aoFechar}
      titulo="Reativar empresa"
      descricao={nomeDaEmpresa(e)}
      fecharAoClicarFora={false}
      acoes={
        <>
          <Button onClick={aoFechar}>Cancelar</Button>
          <Button
            variante="solido"
            disabled={reativar.isPending}
            onClick={() => {
              if (motivo.trim() === "") return setSemMotivo(true);
              reativar.mutate();
            }}
          >
            {reativar.isPending ? "Reativando…" : "Reativar empresa"}
          </Button>
        </>
      }
    >
      <label className="wl-field wl-field--cheio">
        <span className="wl-field__label">Motivo</span>
        <textarea className="wl-input h-auto w-full resize-none pt-3" rows={3} maxLength={500} value={motivo} onChange={(ev) => setMotivo(ev.target.value)} aria-invalid={erroDoMotivo ? true : undefined} />
        <span className={erroDoMotivo ? "wl-field__hint text-critical-ink" : "wl-field__hint"}>{erroDoMotivo ?? "Por que a empresa volta. Fica na auditoria."}</span>
      </label>
      {erroGeral && (
        <p role="alert" className="mt-3 mb-0 text-body text-critical-ink">
          {erroGeral}
        </p>
      )}
    </Dialogo>
  );
}

type Item = { chave: string; rotulo: string; rotuloNoCelular?: string; href?: string; aoAbrir?: () => void };

export function AcoesDaEmpresa({ e, aoConcluir }: { e: DetalheDaEmpresaL2; aoConcluir: (nova: DetalheDaEmpresaL2, frase: string) => void }) {
  const [menu, setMenu] = useState(false);
  const [reativando, setReativando] = useState(false);
  const base = `/empresas/${e.id}`;

  const itens: Item[] = [
    ...(e.acoes.entrar_como_suporte ? [{ chave: "suporte", rotulo: "Entrar como suporte", href: `${base}/suporte` }] : []),
    ...(e.acoes.estender_teste ? [{ chave: "estender", rotulo: "Estender teste", href: `${base}/estender-teste` }] : []),
    ...(e.acoes.mudar_plano ? [{ chave: "plano", rotulo: "Mudar plano", href: `${base}/mudar-plano` }] : []),
    ...(e.acoes.reativar ? [{ chave: "reativar", rotulo: "Reativar", rotuloNoCelular: "Reativar empresa", aoAbrir: () => setReativando(true) }] : []),
    ...(e.acoes.suspender ? [{ chave: "suspender", rotulo: "Suspender", rotuloNoCelular: "Suspender empresa", href: `${base}/suspender` }] : []),
  ];
  if (itens.length === 0) return null;

  return (
    <>
      {/* Desktop: os botões do detalhe. O principal é o Entrar como suporte; Suspender fica quieto. */}
      <div className="flex flex-wrap items-center gap-2 max-md:hidden">
        {itens.map((i) => {
          const classe = i.chave === "suporte" ? "wl-btn wl-btn--solid" : i.chave === "suspender" ? "wl-btn wl-btn--quiet text-critical-ink" : "wl-btn";
          return i.href ? (
            <Link key={i.chave} href={i.href} className={classe}>
              {i.rotulo}
            </Link>
          ) : (
            <button key={i.chave} type="button" className={classe} onClick={i.aoAbrir}>
              {i.rotulo}
            </button>
          );
        })}
      </div>

      {/* Celular: um botão que abre o menu de ações (Plat-Empresa-Acoes-Mobile). */}
      <button type="button" className="wl-btn md:hidden" aria-haspopup="dialog" onClick={() => setMenu(true)}>
        <Icone de={Ellipsis} />
        Ações
      </button>
      {menu && (
        <Gaveta aberto aoFechar={() => setMenu(false)} titulo={nomeDaEmpresa(e)} descricao={e.situacao.rotulo} lado="baixo">
          <ul className="m-0 flex list-none flex-col p-0">
            {itens.map((i) => {
              const conteudo = (
                <>
                  <span className="flex-1 text-left">{i.rotuloNoCelular ?? i.rotulo}</span>
                  <Icone de={ChevronRight} />
                </>
              );
              const classe = "flex min-h-11 w-full items-center gap-3 border-b border-line py-3 text-body text-ink no-underline";
              return (
                <li key={i.chave}>
                  {i.href ? (
                    <Link href={i.href} className={classe}>
                      {conteudo}
                    </Link>
                  ) : (
                    <button
                      type="button"
                      className={classe}
                      onClick={() => {
                        setMenu(false);
                        i.aoAbrir?.();
                      }}
                    >
                      {conteudo}
                    </button>
                  )}
                </li>
              );
            })}
            <li>
              <Link href={`/auditoria?empresa=${e.id}`} className="flex min-h-11 w-full items-center gap-3 py-3 text-body text-ink no-underline">
                <span className="flex-1 text-left">Auditoria</span>
                <Icone de={ChevronRight} />
              </Link>
            </li>
          </ul>
        </Gaveta>
      )}

      {reativando && <ReativarEmpresa e={e} aoFechar={() => setReativando(false)} aoConcluir={(nova) => { setReativando(false); aoConcluir(nova, "Empresa reativada."); }} />}
    </>
  );
}
