"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Escolha, TextField } from "@/design-system";
import { plataforma, type PedidoDeSuspender } from "@/lib/api";
import { nomeDaEmpresa } from "@/lib/painel-plataforma";
import { useSessaoDoPainel } from "@/lib/sessao-plataforma";
import { erroDoCampo, EstadoDaPagina, FormularioDeAcao, Nota, useEmpresaDaAcao } from "./FormularioDeAcao";

// Referência: docs/telas/html/Plat-Suspender-Desktop.dc.html e -Mobile. Contrato: docs/api/plataforma.md, "Suspender · leva 2" (PLT-17).
// Os motivos vêm da API, só os que o estado permite; o nome é comparado pela API (422 `nome_nao_confere`).

/** Dica de cada motivo (texto da `PLT-17` nas telas da leva 2). O motivo que não está aqui sai sem dica. */
const DICA_DO_MOTIVO: Record<string, string> = {
  inadimplencia: "A empresa volta sozinha ao pagar a fatura atrasada.",
  uso_indevido: "A empresa só volta por Reativar.",
};

/** Suspender empresa (`Plat-Suspender`): motivo, detalhe e o nome da empresa para confirmar. Pede 2 etapas recentes (ADR 0046, item 5). */
export function SuspenderEmpresa({ id }: { id: number }) {
  const { executarComReconfirmacao } = useSessaoDoPainel();
  const { consulta, empresa, concluir } = useEmpresaDaAcao(id, "suspender");
  const opcoes = useQuery({ queryKey: ["plataforma", "empresa", id, "suspender"], queryFn: () => plataforma.opcoesDeSuspender(id), retry: false, enabled: empresa !== undefined });
  const [motivo, setMotivo] = useState<string | null>(null);
  const [detalhe, setDetalhe] = useState("");
  const [nome, setNome] = useState("");
  const [semDetalhe, setSemDetalhe] = useState(false);

  const voltar = `/empresas/${id}`;
  const o = opcoes.data;
  const motivoEscolhido = motivo ?? o?.motivos[0]?.codigo ?? "";

  const enviar = useMutation({
    mutationFn: () => executarComReconfirmacao(() => plataforma.suspender(id, { motivo: motivoEscolhido as PedidoDeSuspender["motivo"], detalhe: detalhe.trim(), nome_confirmacao: nome.trim() })),
    onSuccess: (nova) => concluir(nova, "Empresa suspensa."),
  });

  if (consulta.isError) return <EstadoDaPagina erro={consulta.error} voltar={voltar} />;
  if (opcoes.isError) return <EstadoDaPagina erro={opcoes.error} voltar={voltar} />;
  if (!empresa || !o) return <EstadoDaPagina voltar={voltar} />;

  const erroDoDetalhe = semDetalhe && detalhe.trim() === "" ? "Escreva o detalhe." : erroDoCampo(enviar.error, "detalhe");

  return (
    <FormularioDeAcao
      titulo="Suspender empresa"
      apoio={nomeDaEmpresa(empresa)}
      voltar={voltar}
      rotuloDoBotao="Suspender empresa"
      critico
      pronto={motivoEscolhido !== "" && nome.trim() !== ""}
      enviando={enviar.isPending}
      erro={enviar.error}
      aoEnviar={() => {
        if (detalhe.trim() === "") return setSemDetalhe(true);
        enviar.mutate();
      }}
    >
      <Nota critica>A empresa passa a só ver e exportar os dados: não cria locações, vendas nem cobranças. Contratos já assinados com os clientes dela continuam valendo.</Nota>
      <Escolha rotulo="Motivo" opcoes={o.motivos.map((m) => ({ valor: m.codigo, titulo: m.rotulo, apoio: DICA_DO_MOTIVO[m.codigo] }))} valor={motivoEscolhido} aoMudar={setMotivo} />
      <label className="wl-field wl-field--cheio">
        <span className="wl-field__label">Detalhe</span>
        <textarea className="wl-input h-auto w-full resize-none pt-3" rows={4} maxLength={500} value={detalhe} onChange={(ev) => setDetalhe(ev.target.value)} aria-invalid={erroDoDetalhe ? true : undefined} />
        <span className={erroDoDetalhe ? "wl-field__hint text-critical-ink" : "wl-field__hint"}>{erroDoDetalhe ?? "Para a equipe. Não vai no e-mail."}</span>
      </label>
      <Nota>Os administradores recebem um e-mail com o motivo.</Nota>
      <TextField cheio rotulo="Digite o nome da empresa para confirmar" value={nome} onChange={(ev) => setNome(ev.target.value)} autoComplete="off" />
    </FormularioDeAcao>
  );
}
