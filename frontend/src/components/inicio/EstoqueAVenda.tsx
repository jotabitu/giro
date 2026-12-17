"use client";

// Bloco do ticket médio no início (T-487; VEN-12). Os blocos "Estoque à venda" e "Parados à venda" saíram na T-543
// (VEI-18, VEI-20 substituídas). Referência: docs/telas/html/Main.dc.html e Gerente-Desktop.dc.html.
// Tudo vem calculado e com os textos da API; aqui só se mostra. Sem o bloco na resposta, nada aparece.
import { KpiTile, Panel } from "@/design-system";
import type { TicketMedio } from "@/lib/api";
import { dinheiro } from "@/lib/formatos";

/** "Ticket médio do mês" (VEN-12). Até o fluxo de venda concluir vendas, a API manda o mês sem vendas. */
export function BlocoTicketMedio({ t }: { t: TicketMedio }) {
  return (
    <Panel titulo="Ticket médio do mês" subtitulo={t.subtitulo}>
      {t.ticket_centavos == null ? (
        <div className="wl-kpi">
          <div className="wl-kpi__label">Ticket médio do mês</div>
          <div className="mt-1">{t.vazio}</div>
        </div>
      ) : (
        <>
          <KpiTile rotulo={t.rotulo} valor={dinheiro(t.ticket_centavos)} contexto={t.resumo ?? undefined} />
          {t.comparacao && <p className="mt-3 text-body text-ink-muted">{t.comparacao}</p>}
        </>
      )}
    </Panel>
  );
}
