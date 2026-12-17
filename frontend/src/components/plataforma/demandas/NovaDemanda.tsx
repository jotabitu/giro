"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { demandas } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { corpoDoFormulario, FormularioDaDemanda, formularioVazio, type FormularioDeDemanda } from "./FormularioDaDemanda";
import { ImagensDaNovaDemanda } from "./ImagensDaDemanda";
import { CHAVE_DAS_DEMANDAS } from "./QuadroDeDemandas";

/** Nova demanda (Plat-Demanda-Nova, PLT-24). Criada, abre a página dela. `?versao=` vem do kanban de uma versão. */
export function NovaDemanda() {
  const router = useRouter();
  const cliente = useQueryClient();
  const versao = useSearchParams().get("versao");
  const opcoes = useQuery({ queryKey: [...CHAVE_DAS_DEMANDAS, "opcoes"], queryFn: () => demandas.opcoes() });
  const [imagens, setImagens] = useState<File[]>([]);
  // A demanda primeiro; as imagens depois, uma por vez (a API recebe uma por envio). A que falhar não segura a
  // demanda: a página dela diz quantas faltaram.
  const criar = useMutation({
    mutationFn: async (f: FormularioDeDemanda) => {
      const criada = await demandas.criar(corpoDoFormulario(f));
      let falharam = 0;
      for (const arquivo of imagens) {
        try {
          await demandas.anexarImagem(criada.codigo, arquivo);
        } catch {
          falharam += 1;
        }
      }
      return { ...criada, falharam };
    },
    onSuccess: (r) => {
      void cliente.invalidateQueries({ queryKey: CHAVE_DAS_DEMANDAS });
      router.push(`/demandas/${r.codigo}${r.falharam ? `?imagens_falharam=${r.falharam}` : ""}`);
    },
  });

  if (opcoes.isError) {
    return (
      <p role="alert" className="text-body">
        {mensagemDoErro(opcoes.error)}
      </p>
    );
  }
  if (!opcoes.data) {
    return (
      <p className="text-body text-ink-muted" aria-busy="true">
        Carregando…
      </p>
    );
  }
  const versaoValida = versao && opcoes.data.versoes.some((v) => String(v.id) === versao) ? versao : null;
  return (
    <FormularioDaDemanda
      modo="nova"
      codigo={opcoes.data.proximo_codigo}
      inicial={formularioVazio(versaoValida)}
      opcoes={opcoes.data}
      ocupado={criar.isPending || criar.isSuccess}
      erro={criar.error}
      voltarPara="/demandas"
      imagens={<ImagensDaNovaDemanda arquivos={imagens} aoMudar={setImagens} />}
      aoEnviar={(f) => criar.mutate(f)}
    />
  );
}
