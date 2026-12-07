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

const MOTIVO_DE_FICAR_DE_FORA: Record<string, string> = {
  paga: "já está paga",
  cancelada: "já está cancelada",
  enviada_agora: "acabou de ser cobrada",
  nao_encontrada: "não foi encontrada",
};

/** "FAT-0003 não foi cobrada: já está paga." */
export const frasesDasIgnoradas = (r: LoteCobrado): string[] => r.ignoradas.map((i) => `${i.codigo} não foi cobrada: ${MOTIVO_DE_FICAR_DE_FORA[i.motivo] ?? i.motivo}.`);

/** Cobrar todas atrasadas (`Plat-Cobrar-Lote`): diálogo sobre a Cobrança, com as faturas que a tela mostrou. */
export function CobrarAtrasadas() {
  const router = useRouter();
  const cliente = useQueryClient();
  const { executarComReconfirmacao } = useSessaoDoPainel();
  const consulta = useQuery({ queryKey: ["plataforma", "lote-de-atrasadas"], queryFn: () => plataforma.atrasadasParaCobrar(), retry: false });
  const lote = consulta.data;
  const enviar = useMutation({
    mutationFn: (codigos: string[]) => executarComReconfirmacao(() => plataforma.cobrarAtrasadas(codigos)),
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
      descricao="Cada empresa recebe a própria cobrança, com o valor e o link dela."
      acoes={
        <>
          <Link href="/cobranca" className="wl-btn">
            {resultado || n === 0 ? "Fechar" : "Cancelar"}
          </Link>
          {lote && n > 0 && !resultado && (
            <Button variante="solido" disabled={enviar.isPending} onClick={() => enviar.mutate(lote.faturas.map((f) => f.codigo))}>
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
              <div key={f.codigo} className="wl-kv">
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
          <p className="m-0 text-caption text-ink-muted">Vai por e-mail, e por WhatsApp a quem aceitou.</p>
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
