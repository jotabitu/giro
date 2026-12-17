"use client";

import { useMutation } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { Button, Dialogo, TextField } from "@/design-system";
import { demandas, type VersaoDoApp } from "@/lib/api";
import { campoDoErro, mensagemDoErro } from "@/lib/erros";

/** Nova versão do app ou edição de uma planejada ou em desenvolvimento (PLT-26). A nova nasce planejada. */
export function DialogoDaVersao({ versao, sugestao, aoFechar, aoSalvar }: { versao: VersaoDoApp | null; sugestao: string; aoFechar: () => void; aoSalvar: (mensagem: string) => void }) {
  const [f, setF] = useState(() => ({ numero: versao?.numero ?? sugestao, objetivo: versao?.objetivo ?? "", previsao: versao?.previsao ?? "" }));
  const salvar = useMutation({
    mutationFn: () => {
      const corpo = { numero: f.numero, objetivo: f.objetivo, previsao: f.previsao || null };
      return versao ? demandas.editarVersao(versao.id, corpo) : demandas.criarVersao(corpo);
    },
    onSuccess: (r) => aoSalvar(r.mensagem),
  });
  const erro = salvar.error;
  const geral = erro && !["numero", "previsao"].some((c) => campoDoErro(erro, c)) ? mensagemDoErro(erro) : null;
  return (
    <Dialogo
      aberto
      aoFechar={aoFechar}
      titulo={versao ? `Editar a versão ${versao.numero}` : "Nova versão do app"}
      descricao={versao ? undefined : "A versão nasce planejada. Comece o desenvolvimento quando a equipe começar a trabalhar nela."}
      acoes={
        <>
          <Button variante="quieto" onClick={aoFechar}>
            Fechar
          </Button>
          <Button variante="solido" type="submit" form="formulario-da-versao" disabled={salvar.isPending}>
            {versao ? "Salvar" : "Criar versão"}
          </Button>
        </>
      }
    >
      <form
        id="formulario-da-versao"
        className="flex flex-col gap-4"
        onSubmit={(e) => {
          e.preventDefault();
          salvar.mutate();
        }}
      >
        {geral && (
          <p role="alert" className="m-0 text-body text-critical-ink">
            {geral}
          </p>
        )}
        <TextField cheio rotulo="Número" value={f.numero} maxLength={20} inputMode="decimal" mono onChange={(e) => setF({ ...f, numero: e.target.value })} dica="maior.menor.correção, como 0.5.1" erro={campoDoErro(erro, "numero")} />
        <TextField cheio rotulo="O que entra" value={f.objetivo} maxLength={200} onChange={(e) => setF({ ...f, objetivo: e.target.value })} dica="Opcional. O foco desta versão." />
        <TextField cheio rotulo="Previsão de lançamento" type="date" value={f.previsao} onChange={(e) => setF({ ...f, previsao: e.target.value })} dica="Opcional." erro={campoDoErro(erro, "previsao")} />
      </form>
    </Dialogo>
  );
}

/** Confirmação curta antes de lançar ou cancelar uma versão, ou de cancelar uma demanda. */
export function Confirmar({ titulo, children, rotulo, critico, ocupado, aoConfirmar, aoFechar }: { titulo: string; children: ReactNode; rotulo: string; critico?: boolean; ocupado: boolean; aoConfirmar: () => void; aoFechar: () => void }) {
  return (
    <Dialogo
      aberto
      tamanho="pequeno"
      aoFechar={aoFechar}
      titulo={titulo}
      acoes={
        <>
          <Button variante="quieto" onClick={aoFechar}>
            Voltar
          </Button>
          <Button variante={critico ? "critico" : "solido"} onClick={aoConfirmar} disabled={ocupado}>
            {rotulo}
          </Button>
        </>
      }
    >
      <p className="m-0 text-body">{children}</p>
    </Dialogo>
  );
}
