"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ErroApi, plataforma, type DetalheDoPlano, type ListaDePlanosDoPainel } from "@/lib/api";
import { deixarAvisoParaALista } from "@/lib/aviso-da-lista";
import { corpoDoQueMudou, empresasDoPlano, formularioDoPlano } from "@/lib/planos-plataforma";
import { useSessaoDoPainel } from "@/lib/sessao-plataforma";
import { EstadoDaPagina } from "./FormularioDeAcao";
import { FormularioDePlano } from "./FormularioDePlano";
import { CHAVE_DOS_PLANOS, ListaDePlanos } from "./ListaDePlanos";

// Referência: docs/telas/html/Plat-Plano-Editar-Desktop.dc.html e -Mobile. Contrato: docs/api/plataforma.md, "GET planos/{id}/" e "PATCH planos/{id}/" (PLT-21).
// A API diz o que não pode mudar (`travas`) e a frase do preço (`mensagem_do_preco`); o `PATCH` leva só o que mudou, com o `atualizado_em` que a tela abriu.
// Preço novo vale só para novas assinaturas (PLT-05): a tela não mexe em quem já assina. Pede 2 etapas recentes no envio.

export const chaveDoPlano = (id: number) => ["plataforma", "planos", id] as const;

function Editor({ plano, lista }: { plano: DetalheDoPlano; lista: ListaDePlanosDoPainel }) {
  const router = useRouter();
  const cliente = useQueryClient();
  const { executarComReconfirmacao } = useSessaoDoPainel();
  const [valor, setValor] = useState(() => formularioDoPlano(plano));

  const salvar = useMutation({
    mutationFn: () => executarComReconfirmacao(() => plataforma.editarPlano(plano.id, { ...corpoDoQueMudou(valor, plano), atualizado_em: plano.atualizado_em })),
    onSuccess: (r) => {
      void cliente.invalidateQueries({ queryKey: ["plataforma", "planos"] });
      deixarAvisoParaALista("/planos", r.mensagem);
      router.push("/planos");
    },
  });

  // O selo é de um plano só: a dica diz de quem ele sai.
  const planoComOSelo = lista.resultados.find((p) => p.destaque && p.id !== plano.id)?.nome;
  // Plano que mudou depois que a tela abriu (409): salvar de novo seria recusado, então o botão espera a pessoa abrir a tela de novo.
  const desatualizado = salvar.error instanceof ErroApi && salvar.error.codigo === "plano_mudou";

  return (
    <FormularioDePlano
      titulo="Editar plano"
      apoio={`${plano.nome} · ${empresasDoPlano(plano.empresas_no_plano)}`}
      valor={valor}
      aoMudar={(parcial) => {
        if (!desatualizado) salvar.reset();
        setValor((v) => ({ ...v, ...parcial }));
      }}
      rotulos={lista.rotulos_recursos}
      travas={plano.travas}
      mensagemDoPreco={plano.mensagem_do_preco}
      planoComOSelo={planoComOSelo}
      rotuloDoBotao="Salvar plano"
      enviando={salvar.isPending}
      desabilitado={desatualizado}
      erro={salvar.error ?? undefined}
      aoEnviar={() => salvar.mutate()}
      voltar="/planos"
    />
  );
}

/** Editar plano (`Plat-Plano-Editar`). Só o Dono. */
export function EditarPlano({ id }: { id: number }) {
  const router = useRouter();
  const { eu } = useSessaoDoPainel();
  const pode = eu.pode.planos_e_precos;
  const consulta = useQuery({ queryKey: chaveDoPlano(id), queryFn: () => plataforma.plano(id), enabled: pode, retry: false, staleTime: 0 });
  const lista = useQuery({ queryKey: CHAVE_DOS_PLANOS, queryFn: () => plataforma.listaDePlanos(), enabled: pode });

  useEffect(() => {
    if (!pode) router.replace("/");
  }, [pode, router]);

  if (!pode) return null;
  if (consulta.isError) return <EstadoDaPagina erro={consulta.error} voltar="/planos" />;
  if (lista.isError) return <EstadoDaPagina erro={lista.error} voltar="/planos" />;
  // A gaveta abre por cima da lista (Plat-Plano-Editar): enquanto o plano carrega, só a lista aparece.
  if (!consulta.data || !lista.data) return <ListaDePlanos />;
  return (
    <>
      <ListaDePlanos />
      <Editor plano={consulta.data} lista={lista.data} />
    </>
  );
}
