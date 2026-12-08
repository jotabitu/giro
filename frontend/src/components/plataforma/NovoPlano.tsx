"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { plataforma, type ListaDePlanosDoPainel } from "@/lib/api";
import { deixarAvisoParaALista } from "@/lib/aviso-da-lista";
import { corpoDoFormulario, formularioDaCopia, formularioEmBranco } from "@/lib/planos-plataforma";
import { useSessaoDoPainel } from "@/lib/sessao-plataforma";
import { EstadoDaPagina } from "./FormularioDeAcao";
import { FormularioDePlano } from "./FormularioDePlano";
import { CHAVE_DOS_PLANOS, ListaDePlanos } from "./ListaDePlanos";

// Referência: docs/telas/html/Plat-Plano-Novo-Desktop.dc.html e -Mobile. Contrato: docs/api/plataforma.md, "POST planos/" (PLT-21, CA-525-34 e 35).
// "Começar de" preenche o formulário com o plano escolhido; nada é gravado até "Criar plano". O envio pede 2 etapas recentes.

function Editor({ lista, origemInicial }: { lista: ListaDePlanosDoPainel; origemInicial: number | null }) {
  const router = useRouter();
  const cliente = useQueryClient();
  const { executarComReconfirmacao } = useSessaoDoPainel();
  const planos = lista.resultados;
  const [origem, setOrigem] = useState<number | null>(planos.some((p) => p.id === origemInicial) ? origemInicial : null);
  const escolhido = planos.find((p) => p.id === origem);
  const [valor, setValor] = useState(() => (escolhido ? formularioDaCopia(escolhido) : formularioEmBranco()));

  const criar = useMutation({
    mutationFn: () => executarComReconfirmacao(() => plataforma.criarPlano({ ...corpoDoFormulario(valor), ...(escolhido ? { duplicado_de: escolhido.id } : {}) })),
    onSuccess: (r) => {
      void cliente.invalidateQueries({ queryKey: ["plataforma", "planos"] });
      deixarAvisoParaALista("/planos", r.mensagem);
      router.push("/planos");
    },
  });

  // Trocar o "Começar de" preenche tudo com os dados do plano, como cópia; "Em branco" volta ao vazio.
  function comecarDe(id: number | null) {
    const plano = planos.find((p) => p.id === id);
    setOrigem(plano ? plano.id : null);
    setValor(plano ? formularioDaCopia(plano) : formularioEmBranco());
    criar.reset();
  }

  return (
    <FormularioDePlano
      titulo="Novo plano"
      apoio="Começa sem nenhuma empresa"
      valor={valor}
      aoMudar={(parcial) => {
        criar.reset();
        setValor((v) => ({ ...v, ...parcial }));
      }}
      rotulos={lista.rotulos_recursos}
      planoComOSelo={planos.find((p) => p.destaque)?.nome}
      rotuloDoBotao="Criar plano"
      enviando={criar.isPending}
      erro={criar.error ?? undefined}
      aoEnviar={() => criar.mutate()}
      voltar="/planos"
      topo={
        <label className="wl-field wl-field--cheio">
          <span className="wl-field__label">Começar de</span>
          <select className="wl-input" value={origem === null ? "" : String(origem)} onChange={(ev) => comecarDe(ev.target.value === "" ? null : Number(ev.target.value))}>
            <option value="">Em branco</option>
            {planos.map((p) => (
              <option key={p.id} value={p.id}>
                Cópia do {p.nome}
              </option>
            ))}
          </select>
          <span className="wl-field__hint">Duplicar um plano preenche tudo com os dados dele.</span>
        </label>
      }
    />
  );
}

/** Novo plano (`Plat-Plano-Novo`), em branco ou a partir de `?de={id}` (o "Duplicar" da lista). Só o Dono. */
export function NovoPlano() {
  const router = useRouter();
  const de = Number(useSearchParams().get("de"));
  const { eu } = useSessaoDoPainel();
  const pode = eu.pode.planos_e_precos;
  const lista = useQuery({ queryKey: CHAVE_DOS_PLANOS, queryFn: () => plataforma.listaDePlanos(), enabled: pode });

  useEffect(() => {
    if (!pode) router.replace("/");
  }, [pode, router]);

  if (!pode) return null;
  if (lista.isError) return <EstadoDaPagina erro={lista.error} voltar="/planos" />;
  // A gaveta abre por cima da lista (Plat-Plano-Novo): enquanto os planos carregam, só a lista aparece.
  if (!lista.data) return <ListaDePlanos />;
  return (
    <>
      <ListaDePlanos />
      <Editor lista={lista.data} origemInicial={Number.isInteger(de) && de > 0 ? de : null} />
    </>
  );
}
