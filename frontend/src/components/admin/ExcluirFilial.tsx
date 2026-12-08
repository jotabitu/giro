"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button, Dialogo, TextField } from "@/design-system";
import { filiais, type AcaoDeExcluirFilial } from "@/lib/api";
import { deixarAvisoParaALista } from "@/lib/aviso-da-lista";
import { campoDoErro, mensagemDoErro } from "@/lib/erros";
import { invalidarFiliais } from "@/lib/filial";

// "Excluir filial" da tela Filial (FIL-07, T-537). Referência: Filial-Desktop e Filial-Mobile, painel "Estados desta tela".
// A API decide: `acoes.excluir` traz a confirmação pronta (título, texto, rótulo e o nome a digitar) só com `permitido`.
// A tela libera o botão pela mesma comparação da API (sem espaço nas pontas, sem diferença de maiúsculas); a API confere de novo.

export const LISTA_DE_FILIAIS = "/admin/filiais";

/** A comparação da API: NFC, sem espaço nas pontas, sem diferença de maiúsculas. Acento e espaço do meio contam. */
export function nomeConfere(digitado: string, nome: string): boolean {
  const normalizar = (t: string) => t.normalize("NFC").trim().toLocaleLowerCase("pt-BR");
  return digitado.trim() !== "" && normalizar(digitado) === normalizar(nome);
}

type Props = {
  filialId: number;
  acao: AcaoDeExcluirFilial;
  /** A recusa que fecha a janela (409, 404, rede): a tela mostra a mensagem como veio. */
  aoRecusar: (mensagem: string) => void;
  /** A janela já aberta, para conferir o que ela diz sem clicar (testes). */
  abertoDeInicio?: boolean;
  textoDeInicio?: string;
};

function JanelaDeExcluirFilial({ filialId, acao, aoRecusar, aoSair, textoDeInicio = "" }: Omit<Props, "abertoDeInicio"> & { aoSair: () => void }) {
  const cliente = useQueryClient();
  const router = useRouter();
  const [texto, setTexto] = useState(textoDeInicio);
  const nome = acao.nome_confirmacao ?? "";
  const excluir = useMutation({
    mutationFn: () => filiais.excluir(filialId, texto),
    onSuccess: async ({ mensagem }) => {
      // A filial não existe mais: o detalhe sai do cache antes de as listas, o seletor e o eu serem relidos (hotfix #851).
      const detalhe = ["filiais-admin", "detalhe", filialId];
      await cliente.cancelQueries({ queryKey: detalhe, exact: true });
      cliente.removeQueries({ queryKey: detalhe, exact: true });
      await invalidarFiliais(cliente);
      deixarAvisoParaALista(LISTA_DE_FILIAIS, mensagem);
      router.push(LISTA_DE_FILIAIS);
    },
    onError: (e) => {
      if (campoDoErro(e, "nome_confirmacao")) return; // o 400 fica no campo, com a janela aberta
      aoRecusar(mensagemDoErro(e));
      void cliente.invalidateQueries({ queryKey: ["filiais-admin"] });
      aoSair();
    },
  });
  const fechar = () => {
    if (!excluir.isPending) aoSair();
  };
  const liberado = nomeConfere(texto, nome) && !excluir.isPending;
  return (
    <Dialogo
      aberto
      tamanho="pequeno"
      aoFechar={fechar}
      fecharAoClicarFora={!excluir.isPending}
      titulo={acao.titulo ?? ""}
      descricao={acao.texto ?? undefined}
      acoes={
        // Desktop: "Excluir filial" por último, à direita; celular: empilhado, "Excluir filial" em cima (nota do Design System no #854).
        <div className="flex w-full flex-col-reverse gap-2 md:w-auto md:flex-row">
          <Button variante="quieto" disabled={excluir.isPending} onClick={fechar}>
            Manter filial
          </Button>
          <Button variante="critico" disabled={!liberado} onClick={() => excluir.mutate()}>
            {excluir.isPending ? "Excluindo…" : "Excluir filial"}
          </Button>
        </div>
      }
    >
      {/* Sem <form>: a janela abre dentro do formulário da filial, e o Enter não pode salvar a filial. */}
      <div
        className="flex flex-col gap-3"
        onKeyDown={(e) => {
          if (e.key !== "Enter") return;
          e.preventDefault();
          if (liberado) excluir.mutate();
        }}
      >
        <strong>{nome}</strong>
        <TextField cheio data-autofocus autoComplete="off" rotulo={acao.rotulo_confirmacao ?? ""} value={texto} onChange={(e) => setTexto(e.target.value)} erro={campoDoErro(excluir.error, "nome_confirmacao")} />
      </div>
    </Dialogo>
  );
}

/** O botão (quieto, texto `critical-ink`) e a explicação, só com `permitido`; a janela de confirmação pelo nome. */
export function ExcluirFilial({ abertoDeInicio = false, ...props }: Props) {
  const [aberto, setAberto] = useState(abertoDeInicio);
  if (!props.acao.permitido) return null;
  return (
    <>
      <button type="button" className="wl-btn wl-btn--quiet text-critical-ink" onClick={() => setAberto(true)}>
        Excluir filial
      </button>
      {aberto && <JanelaDeExcluirFilial {...props} aoSair={() => setAberto(false)} />}
    </>
  );
}
