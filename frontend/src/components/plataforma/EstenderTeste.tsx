"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Escolha, SelectField } from "@/design-system";
import { plataforma, type PedidoDeEstenderTeste } from "@/lib/api";
import { dataCurta, dinheiro } from "@/lib/formatos";
import { nomeDaEmpresa } from "@/lib/painel-plataforma";
import { useSessaoDoPainel } from "@/lib/sessao-plataforma";
import { erroDoCampo, EstadoDaPagina, FormularioDeAcao, Nota, useEmpresaDaAcao } from "./FormularioDeAcao";

// Referência: docs/telas/html/Plat-Estender-Teste-Desktop.dc.html e -Mobile. Contrato: docs/api/plataforma.md, "Estender o teste · leva 2" (PLT-18).
// As datas, a 1ª fatura e os motivos vêm da API; a tela não soma dias nem calcula valor.

/** Estender teste (`Plat-Estender-Teste`): só a empresa em teste, com a 1ª fatura ainda não paga. Pede 2 etapas recentes (ADR 0046, item 5). */
export function EstenderTeste({ id }: { id: number }) {
  const { executarComReconfirmacao } = useSessaoDoPainel();
  const { consulta, empresa, concluir } = useEmpresaDaAcao(id, "estender_teste");
  const opcoes = useQuery({ queryKey: ["plataforma", "empresa", id, "estender-teste"], queryFn: () => plataforma.opcoesDeEstenderTeste(id), retry: false, enabled: empresa !== undefined });
  const [dias, setDias] = useState<string | null>(null);
  const [motivo, setMotivo] = useState<string | null>(null);
  const [detalhe, setDetalhe] = useState("");
  const [semDetalhe, setSemDetalhe] = useState(false);

  const voltar = `/empresas/${id}`;
  const o = opcoes.data;
  const escolhida = o ? (o.opcoes.find((x) => String(x.dias) === dias) ?? o.opcoes.find((x) => x.dias === 7) ?? o.opcoes[0]) : undefined;
  const motivoEscolhido = motivo ?? o?.motivos[0]?.codigo ?? "";

  const enviar = useMutation({
    mutationFn: () => {
      if (!escolhida) throw new Error("sem opção");
      return executarComReconfirmacao(() => plataforma.estenderTeste(id, { dias: escolhida.dias as PedidoDeEstenderTeste["dias"], motivo: motivoEscolhido as PedidoDeEstenderTeste["motivo"], detalhe: detalhe.trim() }));
    },
    onSuccess: (nova) => escolhida && concluir(nova, `Teste estendido até ${dataCurta(escolhida.novo_fim)}.`),
  });

  if (consulta.isError) return <EstadoDaPagina erro={consulta.error} voltar={voltar} />;
  if (opcoes.isError) return <EstadoDaPagina erro={opcoes.error} voltar={voltar} />;
  if (!empresa || !o || !escolhida) return <EstadoDaPagina voltar={voltar} />;

  const nome = nomeDaEmpresa(empresa);
  const erroDoDetalhe = semDetalhe && detalhe.trim() === "" ? "Escreva o detalhe." : erroDoCampo(enviar.error, "detalhe");

  return (
    <FormularioDeAcao
      titulo="Estender teste"
      apoio={`${nome} · teste até ${dataCurta(o.teste_fim)}`}
      voltar={voltar}
      rotuloDoBotao={`Estender ${escolhida.dias} dias`}
      pronto
      enviando={enviar.isPending}
      erro={enviar.error}
      aoEnviar={() => {
        if (detalhe.trim() === "") return setSemDetalhe(true);
        enviar.mutate();
      }}
    >
      <Escolha rotulo="Dias a mais" opcoes={o.opcoes.map((x) => ({ valor: String(x.dias), titulo: `+ ${x.dias} dias`, apoio: `até ${dataCurta(x.novo_fim)}` }))} valor={String(escolhida.dias)} aoMudar={setDias} />
      <SelectField cheio rotulo="Motivo" value={motivoEscolhido} onChange={(ev) => setMotivo(ev.target.value)} opcoes={o.motivos.map((m) => ({ valor: m.codigo, rotulo: m.rotulo }))} erro={erroDoCampo(enviar.error, "motivo")} />
      <label className="wl-field wl-field--cheio">
        <span className="wl-field__label">Detalhe</span>
        <textarea className="wl-input h-auto w-full resize-none pt-3" rows={4} maxLength={500} value={detalhe} onChange={(ev) => setDetalhe(ev.target.value)} aria-invalid={erroDoDetalhe ? true : undefined} />
        <span className={erroDoDetalhe ? "wl-field__hint text-critical-ink" : "wl-field__hint"}>{erroDoDetalhe ?? "Para a equipe. Não vai no e-mail."}</span>
      </label>
      <div>
        <div className="wl-kv">
          <span>Novo fim do teste</span>
          <span>{dataCurta(escolhida.novo_fim)}</span>
        </div>
        <div className="wl-kv">
          <span>1ª fatura</span>
          <span>
            {dataCurta(escolhida.primeira_fatura.vencimento)} · {dinheiro(escolhida.primeira_fatura.valor_centavos)}
          </span>
        </div>
      </div>
      <Nota>Os administradores recebem um e-mail com o novo prazo. Fica registrado na auditoria.</Nota>
    </FormularioDeAcao>
  );
}
