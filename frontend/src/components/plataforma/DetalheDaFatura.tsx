"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Gaveta, StatusBadge, Valores } from "@/design-system";
import { plataforma } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { dataCurta, dinheiro } from "@/lib/formatos";
import { ROTULO_DO_STATUS_DA_FATURA, nomeDaEmpresa } from "@/lib/painel-plataforma";

// Referência: docs/telas/html/Plat-Fatura-Desktop.dc.html (gaveta sobre a lista). Contrato: docs/api/plataforma.md, "GET faturas/{id}/" (PLT-14).
// Sem "Desconto", sem "Taxa do Asaas" e sem "Ver notas". O histórico e a situação da nota vêm da API.

export const chaveDaFatura = (id: number) => ["plataforma", "fatura", id] as const;

/** Fatura (`Plat-Fatura`): gaveta sobre a Cobrança. "Baixar recibo" na paga, "Cobrar" na aberta e na atrasada. */
export function DetalheDaFatura({ id }: { id: number }) {
  const router = useRouter();
  const consulta = useQuery({ queryKey: chaveDaFatura(id), queryFn: () => plataforma.fatura(id), retry: false });
  const f = consulta.data;
  const fechar = () => router.push("/cobranca");
  const status = f ? ROTULO_DO_STATUS_DA_FATURA[f.status] : undefined;

  return (
    <Gaveta
      aberto
      lado="direita"
      aoFechar={fechar}
      titulo={f?.codigo ?? "Fatura"}
      descricao={f ? `${nomeDaEmpresa(f.empresa)} · ${f.plano?.nome ?? "—"} · vence ${dataCurta(f.vencimento)}` : undefined}
      acoes={
        <div className="flex flex-wrap justify-end gap-2 bg-surface">
          <Link href="/cobranca" className="wl-btn">
            Fechar
          </Link>
          {f?.acoes.recibo && f.pagamento?.recibo_url && (
            <a href={f.pagamento.recibo_url} className="wl-btn wl-btn--solid" download>
              Baixar recibo
            </a>
          )}
          {f?.acoes.cobrar && (
            <Link href={`/cobranca/${id}/cobrar`} className="wl-btn wl-btn--solid">
              Cobrar
            </Link>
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
          Carregando a fatura…
        </p>
      )}
      {f && status && (
        <div className="flex flex-col gap-5">
          <div>
            <StatusBadge tom={status.tom} compacto>
              {status.rotulo}
            </StatusBadge>
          </div>
          <div>
            <div className="wl-kv">
              <span>{f.descricao}</span>
              <span>{dinheiro(f.valor_centavos)}</span>
            </div>
            <div className="wl-kv font-semibold">
              <span>Total</span>
              <span>{dinheiro(f.valor_centavos)}</span>
            </div>
          </div>
          {f.pagamento && (
            <section aria-label="Pagamento" className="flex flex-col gap-2">
              <h2 className="m-0 text-caption font-semibold uppercase tracking-wide text-ink-muted">Pagamento</h2>
              <Valores
                linhas={[
                  { rotulo: "Forma", valor: f.pagamento.forma_rotulo ?? "—" },
                  { rotulo: "Pago em", valor: f.pagamento.pago_em ? dataCurta(f.pagamento.pago_em) : "—" },
                ]}
              />
            </section>
          )}
          {f.nota && (
            <section aria-label="Nota fiscal" className="flex flex-col gap-2">
              <h2 className="m-0 text-caption font-semibold uppercase tracking-wide text-ink-muted">Nota fiscal</h2>
              <div>
                <StatusBadge tom="info" compacto>
                  {f.nota.rotulo}
                </StatusBadge>
              </div>
            </section>
          )}
          <section aria-label="Histórico" className="flex flex-col gap-2">
            <h2 className="m-0 text-caption font-semibold uppercase tracking-wide text-ink-muted">Histórico</h2>
            <ol className="m-0 flex list-none flex-col gap-2 p-0">
              {f.historico.map((h, i) => (
                <li key={`${h.em}-${i}`} className="flex gap-3 text-body">
                  <span className="w-16 shrink-0 font-mono text-caption text-ink-muted">{dataCurta(h.em)}</span>
                  <span>{h.rotulo}</span>
                </li>
              ))}
            </ol>
          </section>
        </div>
      )}
    </Gaveta>
  );
}
