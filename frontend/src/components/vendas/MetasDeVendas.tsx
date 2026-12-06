"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Button, CampoDeDinheiro, Dialogo, Gaveta, SelectField } from "@/design-system";
import { vendas, type QuadroDeMetas } from "@/lib/api";
import { useCelular } from "@/lib/atrasado";
import { campoDoErro, mensagemDoErro } from "@/lib/erros";
import { useFilial } from "@/lib/filial-escolhida";
import { dinheiro } from "@/lib/formatos";
import { centavosDoTexto } from "@/lib/veiculos";

const FORMULARIO = "metas-de-vendas";

/** Os campos do quadro; vazio é "sem meta". A meta da filial é a soma que a API devolve, atualizada ao salvar. */
export function CamposDasMetas({ quadro, aoSalvar, erro }: { quadro: QuadroDeMetas; aoSalvar: (metas: { vendedor_id: number; valor_centavos: number | null }[]) => void; erro?: unknown }) {
  const [textos, setTextos] = useState<Record<number, string>>(() => Object.fromEntries(quadro.vendedores.map((v) => [v.vendedor.id, v.valor_centavos == null ? "" : dinheiro(v.valor_centavos)])));
  const enviar = (e: FormEvent) => {
    e.preventDefault();
    aoSalvar(quadro.vendedores.map((v) => ({ vendedor_id: v.vendedor.id, valor_centavos: centavosDoTexto(textos[v.vendedor.id] ?? "") })));
  };
  const erroDasMetas = erro ? (campoDoErro(erro, "metas") ?? mensagemDoErro(erro)) : null;
  return (
    <form id={FORMULARIO} onSubmit={enviar} className="flex flex-col gap-4" noValidate>
      <div className="grid gap-3 md:grid-cols-2">
        {quadro.vendedores.map((v) => (
          <CampoDeDinheiro key={v.vendedor.id} cheio prefixo rotulo={v.vendedor.nome} placeholder="Sem meta" value={textos[v.vendedor.id] ?? ""} onChange={(e) => setTextos((t) => ({ ...t, [v.vendedor.id]: e.target.value }))} />
        ))}
      </div>
      {/* Filho direto do form: como último filho de um bloco, o `.wl-kv` perderia a linha de baixo. */}
      <div className="wl-kv">
        <span>Meta da filial</span>
        <span>{quadro.soma_centavos == null ? "Sem meta" : dinheiro(quadro.soma_centavos)}</span>
      </div>
      <p className="m-0 text-caption text-ink-muted">{quadro.ajuda}</p>
      {erroDasMetas && (
        <p role="alert" className="m-0 text-body">
          {erroDasMetas}
        </p>
      )}
    </form>
  );
}

/** "Metas de <mês>" (VEN-09): diálogo no desktop, gaveta de baixo no celular. Só gerente e administrador. */
export function MetasDeVendas({ mes, nomeDoMes, aoFechar }: { mes: string; nomeDoMes: string; aoFechar: () => void }) {
  const celular = useCelular();
  const cliente = useQueryClient();
  const filial = useFilial();
  // Com "Todas as filiais" no cabeçalho, a meta é de uma filial: a pessoa escolhe aqui.
  const [escolhida, setEscolhida] = useState("");
  const todas = filial?.todas ?? false;
  const filialId = todas && escolhida ? Number(escolhida) : undefined;
  const consulta = useQuery({ queryKey: ["vendas", "metas", mes, filialId ?? filial?.escolha ?? null], queryFn: () => vendas.metas(mes, filialId), enabled: !todas || !!escolhida });
  const quadro = consulta.data;
  const salvar = useMutation({
    mutationFn: (metas: { vendedor_id: number; valor_centavos: number | null }[]) => vendas.definirMetas({ filial_id: quadro!.filial.id, mes, metas }),
    onSuccess: async () => {
      await cliente.invalidateQueries({ queryKey: ["vendas"] });
      aoFechar();
    },
  });

  const corpo = (
    <div className="flex flex-col gap-4">
      {todas && (
        <SelectField cheio rotulo="Filial" vazio="Escolha a filial" value={escolhida} onChange={(e) => (setEscolhida(e.target.value), salvar.reset())} opcoes={(filial?.filiais ?? []).map((f) => ({ valor: String(f.id), rotulo: f.nome }))} />
      )}
      {consulta.isLoading && (
        <p className="m-0 text-body text-ink-muted" aria-busy="true">
          Carregando as metas…
        </p>
      )}
      {consulta.isError && (
        <p role="alert" className="m-0 text-body">
          {mensagemDoErro(consulta.error)}
        </p>
      )}
      {quadro && <CamposDasMetas key={quadro.filial.id} quadro={quadro} aoSalvar={(m) => salvar.mutate(m)} erro={salvar.error} />}
    </div>
  );
  const botoes = (
    <>
      <Button variante="quieto" onClick={aoFechar}>
        Cancelar
      </Button>
      <Button variante="solido" type="submit" form={FORMULARIO} disabled={!quadro || quadro.vendedores.length === 0 || salvar.isPending}>
        Salvar metas
      </Button>
    </>
  );
  // Na gaveta do celular, os botões ocupam a largura, com "Salvar metas" em cima (a referência).
  const acoes = celular ? <div className="flex w-full flex-col-reverse gap-2">{botoes}</div> : botoes;
  const props = { aberto: true, aoFechar, titulo: `Metas de ${nomeDoMes}`, descricao: quadro?.texto, acoes, fecharAoClicarFora: false, children: corpo };
  return celular ? <Gaveta lado="baixo" {...props} /> : <Dialogo {...props} />;
}
