import Link from "next/link";
import type { ReactNode } from "react";
import { StatusBadge } from "@/design-system";
import type { VendaDetalhe } from "@/lib/api";
import { dinheiro, placa } from "@/lib/formatos";
import { tomDaVenda } from "@/lib/vendas";

// Referência: docs/telas/html/Venda-Desktop.dc.html e Venda-Mobile.dc.html, "Venda da locação com compra" (T-523, VEN-29).
// A venda segue a locação: sem etapas e sem ações. Situação, tipo de contrato e motivo vêm da API.

function Linha({ rotulo, children }: { rotulo: string; children: ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-3 border-b border-line py-[11px] text-body last:border-b-0">
      <dt className="text-ink-muted">{rotulo}</dt>
      <dd className="m-0 text-right font-medium">{children}</dd>
    </div>
  );
}

export function DetalheDaVendaDaLocacao({ venda }: { venda: VendaDetalhe }) {
  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-col gap-3">
        <nav aria-label="Caminho" className="text-caption text-ink-muted">
          <Link href="/vendas" className="text-ink-muted">
            Vendas
          </Link>{" "}
          / {venda.codigo}
        </nav>
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="m-0 text-title md:text-display">
            {venda.codigo} · {venda.comprador_nome}
          </h1>
          <StatusBadge tom={tomDaVenda(venda.status)}>{venda.situacao_texto}</StatusBadge>
          {venda.transferencia.pendente && <StatusBadge tom="alerta">Falta a transferência no Detran</StatusBadge>}
        </div>
      </header>
      <section className="wl-panel max-w-[720px]" aria-label="Dados da venda">
        <dl className="m-0">
          <Linha rotulo="Cliente">{venda.comprador_nome}</Linha>
          <Linha rotulo="Veículo">
            {venda.veiculo.modelo} · <span className="wl-mono">{placa(venda.veiculo.placa)}</span>
          </Linha>
          <Linha rotulo="Vendedor">{venda.vendedor?.nome ?? "Sem vendedor"}</Linha>
          <Linha rotulo="Valor">{dinheiro(venda.preco_final_centavos)}</Linha>
          <Linha rotulo="Tipo de contrato">
            <StatusBadge tom="info" compacto>
              {venda.tipo_contrato_rotulo}
            </StatusBadge>
          </Linha>
          {venda.locacao && (
            <Linha rotulo="Locação">
              <span className="flex flex-wrap items-center justify-end gap-2.5">
                <span className="wl-mono">{venda.locacao.codigo}</span>
                <Link href={`/locacoes/${venda.locacao.id}`} className="wl-btn wl-btn--sm wl-btn--quiet min-h-[44px] no-underline md:min-h-0">
                  Ver locação
                </Link>
              </span>
            </Linha>
          )}
          {venda.motivo_cancelamento && <Linha rotulo="Motivo">{venda.motivo_cancelamento}</Linha>}
        </dl>
      </section>
    </div>
  );
}
