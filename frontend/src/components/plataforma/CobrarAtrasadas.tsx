"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Aviso, Button, Dialogo } from "@/design-system";
import { plataforma, type LoteCobrado } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { dinheiro } from "@/lib/formatos";
import { plural } from "@/lib/painel-plataforma";
import { ReconfirmacaoCancelada } from "@/lib/reconfirmar-2fa";
import { CHAVE_DOS_CONTADORES, useSessaoDoPainel } from "@/lib/sessao-plataforma";

// Referência: docs/telas/html/Plat-Cobrar-Lote-Desktop.dc.html. Contrato: docs/api/plataforma.md, "GET e POST faturas/cobrar-atrasadas/" (PLT-19).
// O POST pede 2 etapas recentes (ADR 0046, item 5): `executarComReconfirmacao` abre o código e repete o pedido.

const FRASE_DA_IGNORADA: Record<string, (fatura: string) => string> = {
  paga: (f) => `${f} não foi cobrada: já está paga.`,
  cancelada: (f) => `${f} não foi cobrada: já está cancelada.`,
  enviada_agora: (f) => `${f} não foi cobrada de novo: a cobrança acabou de ser enviada.`,
  nao_encontrada: (f) => `${f} não foi cobrada: fatura não encontrada.`,
};

/** "FAT-0003 não foi cobrada: já está paga." */
export const frasesDasIgnoradas = (r: LoteCobrado): string[] => r.ignoradas.map((i) => (FRASE_DA_IGNORADA[i.motivo] ?? ((f: string) => `${f} não foi cobrada.`))(i.codigo ?? `Fatura ${i.id}`));

/** Cobrar todas atrasadas (`Plat-Cobrar-Lote`): diálogo sobre a Cobrança, com as faturas que a tela mostrou. */
export function CobrarAtrasadas() {
  const router = useRouter();
  const cliente = useQueryClient();
  const { executarComReconfirmacao } = useSessaoDoPainel();
  const consulta = useQuery({ queryKey: ["plataforma", "lote-de-atrasadas"], queryFn: () => plataforma.atrasadasParaCobrar(), retry: false });
  const lote = consulta.data;
  const enviar = useMutation({
    mutationFn: (ids: number[]) => executarComReconfirmacao(() => plataforma.cobrarAtrasadas(ids)),
    onSuccess: () => {
      void cliente.invalidateQueries({ queryKey: ["plataforma", "faturas"] });
      void cliente.invalidateQueries({ queryKey: CHAVE_DOS_CONTADORES });
    },
  });
  const fechar = () => router.push("/cobranca");
  const n = lote?.faturas.length ?? 0;
  const resultado = enviar.data;

  return (
    <Dialogo
      aberto
      aoFechar={fechar}
      titulo={lote ? (n === 0 ? "Cobrar faturas atrasadas" : `Cobrar ${n} ${n === 1 ? "fatura atrasada" : "faturas atrasadas"}`) : "Cobrar faturas atrasadas"}
      descricao="Mensagem individual para cada empresa"
      acoes={
        <>
          <Link href="/cobranca" className="wl-btn">
            {resultado || n === 0 ? "Fechar" : "Cancelar"}
          </Link>
          {lote && n > 0 && !resultado && (
            <Button variante="solido" disabled={enviar.isPending} onClick={() => enviar.mutate(lote.faturas.map((f) => f.id))}>
              {enviar.isPending ? "Enviando…" : `Enviar ${plural(n, "cobrança", "cobranças")}`}
            </Button>
          )}
        </>
      }
    >
      {consulta.isError && (
        <p role="alert" className="m-0 text-body text-critical-ink">
          {mensagemDoErro(consulta.error)}
        </p>
      )}
      {consulta.isPending && (
        <p className="m-0 text-body text-ink-muted" aria-busy="true">
          Carregando as faturas…
        </p>
      )}
      {lote && n === 0 && !resultado && <p className="m-0 text-body text-ink-muted">Nenhuma fatura atrasada.</p>}
      {lote && n > 0 && (
        <div className="flex flex-col gap-4">
          <div>
            {lote.faturas.map((f) => (
              <div key={f.id} className="wl-kv">
                <span>
                  {f.empresa.nome_exibicao ?? "Empresa apagada"}
                  <span className="wl-cell-sub">
                    {f.codigo} · {f.dias_atraso} {f.dias_atraso === 1 ? "dia" : "dias"} atrasada
                  </span>
                </span>
                <span>{dinheiro(f.valor_centavos)}</span>
              </div>
            ))}
            <div className="wl-kv font-semibold">
              <span>Total</span>
              <span>{dinheiro(lote.total_centavos)}</span>
            </div>
          </div>
          <p className="m-0 rounded-lg bg-surface-sunken p-4 text-caption text-ink-muted">Cada empresa recebe a própria cobrança pelos canais da fatura: e-mail e, com o aceite, WhatsApp. O texto é fixo. A fatura aberta não entra.</p>
        </div>
      )}
      {resultado && (
        <div className="mt-4 flex flex-col gap-2">
          <p role="status" className="m-0 text-body font-medium">
            {resultado.enviadas === 1 ? "1 cobrança enviada." : `${resultado.enviadas} cobranças enviadas.`}
          </p>
          {frasesDasIgnoradas(resultado).map((frase) => (
            <p key={frase} className="m-0 text-body text-ink-muted">
              {frase}
            </p>
          ))}
        </div>
      )}
      {enviar.isError && !(enviar.error instanceof ReconfirmacaoCancelada) && (
        <div className="mt-4">
          <Aviso tom="critico">{mensagemDoErro(enviar.error)}</Aviso>
        </div>
      )}
    </Dialogo>
  );
}
