"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Button, CampoDeDinheiro, Dialogo, SelectField, TextField } from "@/design-system";
import { precos as api, type CobrancaDoExtra, type ExtraDePreco } from "@/lib/api";
import { campoDoErro, mensagemDoErro } from "@/lib/erros";
import { reaisDoCentavos, ROTULO_DA_COBRANCA } from "@/lib/precos";
import { centavosDoTexto } from "@/lib/veiculos";

const OPCOES = (Object.keys(ROTULO_DA_COBRANCA) as CobrancaDoExtra[]).map((valor) => ({ valor, rotulo: ROTULO_DA_COBRANCA[valor] }));

/** "Novo extra" e "Editar extra" (LOC-02): nome, valor e cobrança. A API valida; mudar o valor vale só para locações novas. */
export function DialogoDoExtra({ extra, aoFechar, aoConcluir }: { extra: ExtraDePreco | null; aoFechar: () => void; aoConcluir: (aviso: string) => void }) {
  const cliente = useQueryClient();
  const [nome, setNome] = useState(extra?.nome ?? "");
  const [valor, setValor] = useState(extra ? reaisDoCentavos(extra.valor_centavos) : "");
  const [cobranca, setCobranca] = useState<CobrancaDoExtra>(extra?.cobranca ?? "por_periodo");
  const [erroLocal, setErroLocal] = useState<string | null>(null);

  const salvar = useMutation({
    mutationFn: async () => {
      const centavos = centavosDoTexto(valor);
      if (centavos === null) {
        setErroLocal("Informe um valor em reais, como 15,00.");
        throw new Error("valor");
      }
      setErroLocal(null);
      const corpo = { nome, valor_centavos: centavos, cobranca };
      return extra ? api.alterarExtra(extra.id, corpo) : api.criarExtra(corpo);
    },
    onSuccess: async () => {
      await cliente.invalidateQueries({ queryKey: ["precos", "extras"] });
      aoConcluir(extra ? "Extra salvo. O novo valor vale para locações novas." : "Extra criado.");
    },
  });
  const erro = erroLocal ? null : salvar.error;

  return (
    <Dialogo
      aberto
      aoFechar={aoFechar}
      titulo={extra ? `Editar ${extra.nome}` : "Novo extra"}
      descricao="Mudar o valor vale para locações novas. Quem já assinou mantém o valor da assinatura."
      fecharAoClicarFora={false}
      acoes={
        <>
          <Button variante="quieto" onClick={aoFechar}>
            Cancelar
          </Button>
          <Button variante="solido" disabled={salvar.isPending || !nome.trim()} onClick={() => salvar.mutate()}>
            {salvar.isPending ? "Salvando…" : "Salvar extra"}
          </Button>
        </>
      }
    >
      <form
        className="flex flex-col gap-4"
        onSubmit={(e) => {
          e.preventDefault();
          if (!salvar.isPending && nome.trim()) salvar.mutate();
        }}
      >
        <TextField cheio rotulo="Nome" placeholder="Ex.: Capacete extra" value={nome} onChange={(e) => setNome(e.target.value)} erro={campoDoErro(erro, "nome")} autoFocus />
        <CampoDeDinheiro cheio rotulo="Valor" mono autoComplete="off" value={valor} onChange={(e) => setValor(e.target.value)} erro={erroLocal ?? campoDoErro(erro, "valor_centavos")} />
        <SelectField cheio rotulo="Cobrança" opcoes={OPCOES} value={cobranca} onChange={(e) => setCobranca(e.target.value as CobrancaDoExtra)} erro={campoDoErro(erro, "cobranca")} />
        {erro && !(erro as { campos?: unknown }).campos && (
          <p role="alert" className="m-0 rounded-md bg-critical-soft p-3 text-caption text-critical-ink">
            {mensagemDoErro(erro)}
          </p>
        )}
      </form>
    </Dialogo>
  );
}
