"use client";

import Link from "next/link";
import { Panel, StatusBadge } from "@/design-system";
import { useAgora } from "@/lib/ambiente";
import { dinheiroSemZeros } from "@/lib/formatos";
import { linkDoWhatsApp, tomDaVenda, ultimoContato } from "@/lib/vendas";
import { LinhaDoPainel, ListaDoPainel, Vazio } from "./comuns";
import { useResumoDoVendedor } from "./NumerosDoVendedor";

// Referência: docs/telas/html/Vendedor-Desktop.dc.html e Vendedor-Mobile.dc.html (T-503, VEN-16, VEN-19).
// As propostas para retornar vêm do resumo de vendas (`propostas_para_retornar`): as abertas do vendedor, da mais antiga
// para a mais recente pelo último contato, com o celular do cliente para o WhatsApp (que não conta como contato, VEN-16).
// O resumo traz o estado (`status`, só para o tom do selo), a forma (`forma_texto`) e o texto da situação. Sem o recurso de vendas no plano
// (403 PLT-12), o bloco não aparece.

export function PropostasDoVendedor() {
  const agora = useAgora();
  const { data: r } = useResumoDoVendedor();
  if (!r) return null;
  const itens = r.propostas_para_retornar;
  return (
    <Panel titulo={itens.length > 0 ? `Propostas para retornar · ${itens.length}` : "Propostas para retornar"} subtitulo={itens.length > 0 ? "da mais antiga para a mais recente" : undefined}>
      {itens.length === 0 ? (
        <Vazio>{r.propostas_vazio ?? "Você não tem propostas abertas."}</Vazio>
      ) : (
        <ListaDoPainel rotulo="Propostas para retornar">
          {itens.map((p) => (
            <LinhaDoPainel
              empilhar
              key={p.venda_id}
              titulo={
                <Link href={`/vendas/${p.venda_id}`} className="text-ink">
                  {p.comprador_nome}
                </Link>
              }
              apoio={
                <>
                  <span className="wl-mono">{p.codigo}</span>
                  {p.forma_texto && <> · {p.forma_texto}</>} · {p.veiculo}
                  {p.valor_centavos != null && (
                    <>
                      {" "}
                      · <span className="font-semibold text-ink">{dinheiroSemZeros(p.valor_centavos)}</span>
                    </>
                  )}{" "}
                  · {ultimoContato(p.ultimo_contato_em, agora)}
                </>
              }
              fim={
                <div className="flex flex-wrap items-center gap-2 sm:justify-end">
                  <StatusBadge tom={tomDaVenda(p.status)} compacto>
                    {p.situacao_texto}
                  </StatusBadge>
                  {p.celular && (
                    <a href={linkDoWhatsApp(p.celular)} target="_blank" rel="noreferrer" className="wl-btn wl-btn--quiet wl-btn--sm">
                      Chamar no WhatsApp
                    </a>
                  )}
                </div>
              }
            />
          ))}
        </ListaDoPainel>
      )}
    </Panel>
  );
}
