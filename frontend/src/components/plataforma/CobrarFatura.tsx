"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Aviso, Button, Gaveta, Valores } from "@/design-system";
import { plataforma, type CobrancaDaFaturaDaPlataforma } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { dataCurta, dinheiro } from "@/lib/formatos";
import { nomeDaEmpresa, plural } from "@/lib/painel-plataforma";
import { CHAVE_DOS_CONTADORES } from "@/lib/sessao-plataforma";
import { chaveDaFatura } from "./DetalheDaFatura";

// Referência: docs/telas/html/Plat-Cobrar-Desktop.dc.html e -Mobile (gaveta sobre a lista). Contrato: docs/api/plataforma.md,
// "GET e POST faturas/{codigo}/cobrar/" (PLT-19). Canais e mensagem só para ler; a cobrança não muda o vencimento nem a régua.
// Não pede 2 etapas recentes. A API segura o clique repetido (60 s); a tela também desliga o botão enquanto envia.

const chaveDaCobranca = (codigo: string) => [...chaveDaFatura(codigo), "cobrar"] as const;

/** Linhas de "Vai por": o e-mail e o WhatsApp como a API mandou (`vai: false` traz o motivo, sem o número). */
export function linhasDeCanais(c: CobrancaDaFaturaDaPlataforma) {
  return c.canais.map((canal) =>
    canal.canal === "email"
      ? { rotulo: "E-mail", valor: canal.destinatarios.join(", ") }
      : { rotulo: "WhatsApp", valor: canal.vai && canal.destino ? canal.destino : `Não vai: ${canal.motivo ?? "sem destino."}` },
  );
}

/** Cobrar fatura (`Plat-Cobrar`): gaveta sobre a Cobrança. */
export function CobrarFatura({ codigo }: { codigo: string }) {
  const router = useRouter();
  const cliente = useQueryClient();
  const consulta = useQuery({ queryKey: chaveDaCobranca(codigo), queryFn: () => plataforma.cobrancaDaFatura(codigo), retry: false });
  const enviar = useMutation({
    mutationFn: () => plataforma.cobrarFatura(codigo),
    onSuccess: (r) => {
      cliente.setQueryData<CobrancaDaFaturaDaPlataforma>(chaveDaCobranca(codigo), (antes) => (antes ? { ...antes, ja_enviado: r.ja_enviado } : antes));
      void cliente.invalidateQueries({ queryKey: chaveDaFatura(codigo) });
      void cliente.invalidateQueries({ queryKey: CHAVE_DOS_CONTADORES });
    },
  });
  const c = consulta.data;
  const fechar = () => router.push("/cobranca");

  return (
    <Gaveta
      aberto
      lado="direita"
      aoFechar={fechar}
      titulo="Cobrar fatura"
      descricao={c ? `${nomeDaEmpresa({ nome_exibicao: c.empresa.nome_exibicao, cnpj: null })} · ${c.codigo}${c.plano ? ` · ${c.plano.nome}` : ""}` : undefined}
      acoes={
        <div className="flex flex-wrap justify-end gap-2">
          <Link href="/cobranca" className="wl-btn">
            {enviar.isSuccess ? "Fechar" : "Cancelar"}
          </Link>
          {c && (
            <Button variante="solido" disabled={enviar.isPending || enviar.isSuccess} onClick={() => enviar.mutate()}>
              {enviar.isPending ? "Enviando…" : "Enviar cobrança"}
            </Button>
          )}
        </div>
      }
    >
      {consulta.isError && (
        <p role="alert" className="m-0 text-body text-critical-ink">
          {mensagemDoErro(consulta.error)}
        </p>
      )}
      {consulta.isPending && (
        <p className="m-0 text-body text-ink-muted" aria-busy="true">
          Carregando a cobrança…
        </p>
      )}
      {c && (
        <div className="flex flex-col gap-5">
          <Valores
            linhas={[
              { rotulo: "Valor", valor: dinheiro(c.valor_centavos) },
              c.dias_atraso > 0 ? { rotulo: "Venceu em", valor: `${dataCurta(c.vencimento)} · há ${plural(c.dias_atraso, "dia", "dias")}` } : { rotulo: "Vence em", valor: dataCurta(c.vencimento) },
              ...(c.suspensao_automatica_em ? [{ rotulo: "Suspensão automática", valor: dataCurta(c.suspensao_automatica_em) }] : []),
            ]}
          />
          <section aria-label="Vai por" className="flex flex-col gap-2">
            <h2 className="m-0 text-caption font-semibold uppercase tracking-wide text-ink-muted">Vai por</h2>
            <Valores linhas={linhasDeCanais(c)} />
          </section>
          <section aria-label="Mensagem" className="flex flex-col gap-2">
            <h2 className="m-0 text-caption font-semibold uppercase tracking-wide text-ink-muted">Mensagem</h2>
            <p className="m-0 rounded-lg bg-surface-sunken p-4 text-body">{c.mensagem}</p>
            <p className="m-0 text-caption text-ink-muted">O texto é fixo. A cobrança não muda o vencimento nem a régua.</p>
          </section>
          {c.ja_enviado.length > 0 && (
            <section aria-label="Já enviado" className="flex flex-col gap-2">
              <h2 className="m-0 text-caption font-semibold uppercase tracking-wide text-ink-muted">Já enviado</h2>
              <ul className="m-0 flex list-none flex-col gap-2 p-0">
                {c.ja_enviado.map((e, i) => (
                  <li key={`${e.em}-${i}`} className="flex gap-3 text-body">
                    <span className="w-16 shrink-0 font-mono text-caption text-ink-muted">{dataCurta(e.em)}</span>
                    <span>{e.rotulo}</span>
                  </li>
                ))}
              </ul>
            </section>
          )}
          {enviar.isSuccess && (
            <p role="status" className="m-0 text-body font-medium">
              Cobrança enviada.
            </p>
          )}
          {enviar.isError && <Aviso tom="critico">{mensagemDoErro(enviar.error)}</Aviso>}
        </div>
      )}
    </Gaveta>
  );
}
