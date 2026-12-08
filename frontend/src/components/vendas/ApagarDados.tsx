"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { Aviso, Button, Dialogo } from "@/design-system";
import { ErroApi, vendas, type JanelaApagarDados } from "@/lib/api";
import { campoDoErro, mensagemDoErro } from "@/lib/erros";
import { atualizarVendas } from "@/lib/vendas";

// "Apagar dados do interessado" (VEN-28, AUD-06). Referência: Venda-Desktop e Venda-Mobile (T-483). Título, texto, vendas e
// avisos vêm de `acoes.apagar_dados_interessado.janela`; a tela só mostra.

/** O que aparece na venda depois que a janela fecha: o feito ou o 409. */
export type AvisoDosDados = { tom: "info" | "critico"; texto: string };

/** 409 (outra pessoa apagou antes): a janela fecha, a mensagem fica na venda e ela recarrega. Os outros erros ficam na janela. */
export function avisoDoConflito(erro: unknown): AvisoDosDados | null {
  return erro instanceof ErroApi && erro.status === 409 ? { tom: "critico", texto: mensagemDoErro(erro) } : null;
}

export function ApagarDadosDoInteressado({ vendaId, janela, aoFechar, aoAvisar }: { vendaId: number; janela: JanelaApagarDados; aoFechar: () => void; aoAvisar: (a: AvisoDosDados) => void }) {
  const cliente = useQueryClient();
  const id = useId();
  const [motivo, setMotivo] = useState("");
  const concluir = (aviso: AvisoDosDados) => {
    aoAvisar(aviso);
    aoFechar();
    return atualizarVendas(cliente);
  };
  const apagar = useMutation({
    mutationFn: () => vendas.apagarDadosDoInteressado(vendaId, motivo.trim()),
    onSuccess: (r) => concluir({ tom: "info", texto: r.mensagem }),
    onError: (erro) => {
      const aviso = avisoDoConflito(erro);
      return aviso ? concluir(aviso) : undefined;
    },
  });
  const erroDoMotivo = campoDoErro(apagar.error, "motivo");
  return (
    <Dialogo
      aberto
      aoFechar={aoFechar}
      fecharAoClicarFora={false}
      titulo={janela.titulo}
      descricao={janela.texto}
      acoes={
        <>
          <Button variante="quieto" onClick={aoFechar}>
            Cancelar
          </Button>
          <Button variante="solido" disabled={apagar.isPending} onClick={() => apagar.mutate()}>
            {apagar.isPending ? "Apagando…" : "Apagar dados"}
          </Button>
        </>
      }
    >
      <div className="flex flex-col gap-3">
        <ul className="m-0 flex flex-col gap-1 pl-5 text-body">
          {janela.vendas.map((v) => (
            <li key={v.id}>
              <span className="wl-mono">{v.codigo}</span> ({v.veiculo})
            </li>
          ))}
        </ul>
        <p className="m-0 text-body">{[janela.em_andamento, janela.aviso].filter(Boolean).join(" ")}</p>
        <div className={`wl-field wl-field--cheio ${erroDoMotivo ? "wl-field--error" : ""}`}>
          <label className="wl-field__label" htmlFor={id}>
            Motivo
          </label>
          <textarea id={id} data-autofocus className="wl-input h-auto min-h-[84px] resize-none pt-3" rows={3} maxLength={200} value={motivo} onChange={(e) => { apagar.reset(); setMotivo(e.target.value); }} aria-invalid={erroDoMotivo ? true : undefined} aria-describedby={erroDoMotivo ? `${id}-erro` : undefined} />
          {erroDoMotivo && (
            <span id={`${id}-erro`} className="wl-field__hint">
              {erroDoMotivo}
            </span>
          )}
        </div>
        {apagar.isError && !erroDoMotivo && !avisoDoConflito(apagar.error) && <Aviso tom="critico">{mensagemDoErro(apagar.error)}</Aviso>}
      </div>
    </Dialogo>
  );
}
