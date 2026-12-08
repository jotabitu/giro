"use client";

import { useQuery } from "@tanstack/react-query";
import { modelosContrato as api } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";

/**
 * O desenho do PDF do contrato (T-530 e T-532, a referência do dono) só pelas tags, porque o HTML chega sem atributos
 * além de `colspan`: folha branca, tabelas como blocos rebaixados (o rótulo do bloco é o `th` com `colspan`, o nome é o
 * `td` com `colspan`), rótulos (`th`) em cinza, a abertura em `<p><em>` em cinza, cláusulas em `h3`, a faixa da
 * garantia no parágrafo logo depois da lista (borda na cor da marca) e, depois do `hr`, as assinaturas como linhas.
 */
const FOLHA = [
  "rounded-[16px] bg-surface p-5 text-body md:p-8",
  "[&_h1]:mb-1 [&_h1]:text-title [&_h1+p]:mb-4 [&_h1+p>em]:not-italic [&_h1+p>em]:text-ink-muted",
  "[&_h2]:mb-2 [&_h2]:mt-5 [&_h2]:text-heading [&_h3]:mb-0 [&_h3]:mt-3 [&_h3]:font-semibold [&_h3+p]:mt-0 [&_p]:my-2",
  "[&_th[colspan]]:border-b-0 [&_th[colspan]]:font-semibold [&_th[colspan]]:uppercase [&_th[colspan]]:tracking-wider [&_td[colspan]_strong]:uppercase",
  "[&_ul]:my-2 [&_ul]:list-disc [&_ul]:pl-5 [&_ul+p]:rounded-r-[8px] [&_ul+p]:border-l-4 [&_ul+p]:border-brand [&_ul+p]:bg-surface-sunken [&_ul+p]:px-3 [&_ul+p]:py-2",
  "[&_table]:my-2 [&_table]:w-full [&_table]:table-auto [&_table]:border-separate [&_table]:border-spacing-0 [&_table]:rounded-[16px] [&_table]:bg-surface-sunken [&_table]:px-4 [&_table]:py-1",
  "[&_td]:border-b [&_td]:border-line [&_td]:py-1.5 [&_td]:pr-3 [&_td]:align-top [&_th]:border-b [&_th]:border-line [&_th]:py-1.5 [&_th]:pr-3",
  "[&_td]:break-words [&_td]:[overflow-wrap:anywhere] [&_th]:break-words [&_tbody_th]:w-1/3",
  "[&_th]:text-left [&_th]:align-top [&_th]:text-caption [&_th]:font-normal [&_th]:text-ink-muted [&_tbody_tr:last-child>*]:border-b-0",
  "[&_hr]:mt-8 [&_hr]:border-0 [&_hr+table]:table-fixed [&_hr+table]:border-spacing-x-8 [&_hr+table]:border-spacing-y-6 [&_hr+table]:bg-transparent [&_hr+table]:px-0 [&_hr+table_td]:border-b-0 [&_hr+table_td]:border-t [&_hr+table_td]:border-ink [&_hr+table_td]:pt-2",
  "[&_hr+table_td]:text-caption [&_hr+table_td]:text-ink-muted [&_hr+table_strong]:text-body [&_hr+table_strong]:font-semibold [&_hr+table_strong]:text-ink",
  "[&_hr+table_td]:w-1/2 [&_hr+table_td]:align-top [&_hr+table_strong]:block [&_hr+table_br]:hidden",
  // Abaixo de 480 px, uma assinatura por linha: o nome e o CPF ou CNPJ não quebram no meio.
  "max-[480px]:[&_hr+table]:border-spacing-0 max-[480px]:[&_hr+table_tr]:flex max-[480px]:[&_hr+table_tr]:flex-col max-[480px]:[&_hr+table_tr]:gap-6 max-[480px]:[&_hr+table_tr]:pb-6 max-[480px]:[&_hr+table_td]:w-full",
].join(" ");

/**
 * "Ver com dados reais": o HTML já vem renderizado e sanitizado pela API (lista branca de tags, sem atributos, S-09),
 * então só é posto na página como veio. Sem `locacaoId`, a API usa os dados de exemplo.
 */
export function PreviaDoModelo({ modeloId, locacaoId, titulo }: { modeloId: number; locacaoId?: number; titulo: string }) {
  const consulta = useQuery({ queryKey: ["contratos", "previa", modeloId, locacaoId ?? "exemplo"], queryFn: () => api.previa(modeloId, locacaoId) });
  return (
    <section className="flex flex-col gap-2" aria-label={`Prévia · ${titulo}`}>
      {consulta.isPending && (
        <p className="m-0 text-body text-ink-muted" aria-busy="true">
          Montando a prévia…
        </p>
      )}
      {consulta.isError && (
        <p role="alert" className="m-0 rounded-md bg-critical-soft p-3 text-caption text-critical-ink">
          {mensagemDoErro(consulta.error)}
        </p>
      )}
      {consulta.isSuccess && (
        <div className="max-h-[420px] overflow-y-auto rounded-[20px] bg-surface-sunken p-3 md:p-5">
          <div className={FOLHA} dangerouslySetInnerHTML={{ __html: consulta.data }} />
        </div>
      )}
    </section>
  );
}
