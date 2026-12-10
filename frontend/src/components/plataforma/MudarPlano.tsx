"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Escolha } from "@/design-system";
import { ErroApi, plataforma, type CicloDoPainel, type PlanoParaMudarNoPainel, type SimulacaoDaMudanca } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { dinheiro, dataCurta } from "@/lib/formatos";
import { limitesDoPlano, nomeDaEmpresa, precoNoCiclo, ROTULO_DO_CICLO } from "@/lib/painel-plataforma";
import { useSessaoDoPainel } from "@/lib/sessao-plataforma";
import { erroDoCampo, EstadoDaPagina, FormularioDeAcao, Nota, useEmpresaDaAcao } from "./FormularioDeAcao";

// Referência: docs/telas/html/Plat-Mudar-Plano-Desktop.dc.html e -Mobile. Contrato: docs/api/plataforma.md, "Mudar plano ou ciclo · leva 2" (PLT-04).
// A tela não calcula nada: "Hoje", "Depois", a diferença e o texto do caso vêm do `simular`; o botão segue o `tipo` da simulação.

const comPonto = (texto: string) => (texto.endsWith(".") ? texto : `${texto}.`);

/** Segunda linha do cartão do ciclo; os meses cobrados no anual e os preços são os da API (a tela não calcula). */
function apoioDoCiclo(ciclo: CicloDoPainel, plano: PlanoParaMudarNoPainel | undefined, atual: boolean): string {
  if (!plano) return atual ? "Ciclo atual" : "";
  const preco = precoNoCiclo(plano.preco_centavos[ciclo], ciclo, dinheiro);
  const meses = ciclo === "anual" && plano.meses_cobrados_no_anual ? `${plano.meses_cobrados_no_anual} mensalidades pagam 12 meses · ` : "";
  // "Ciclo atual" descreve o contrato de hoje: só junto do preço do plano atual. Com outro plano escolhido, o preço é o do plano novo.
  return `${atual && plano.atual ? "Ciclo atual · " : ""}${meses}${preco}`;
}

/** Botão principal conforme o `tipo` do `simular` (textos do CA da leva 2). */
function rotuloDoBotao(tipo: SimulacaoDaMudanca["tipo"] | undefined, plano: PlanoParaMudarNoPainel | undefined, ciclo: CicloDoPainel): string {
  const nome = plano?.nome ?? "plano";
  if (tipo === "downgrade") return `Agendar o ${nome}`;
  if (tipo === "ciclo") return `Mudar para o ${ciclo}`;
  if (tipo === "desfazer_ciclo") return "Desfazer a mudança";
  return `Mudar para ${nome}`;
}

/** Mudar plano ou ciclo (`Plat-Mudar-Plano`): Dono e Sucesso. Pede 2 etapas recentes no envio (ADR 0046, item 5); o `simular` não pede. */
export function MudarPlano({ id }: { id: number }) {
  const { executarComReconfirmacao } = useSessaoDoPainel();
  const { consulta, empresa, concluir } = useEmpresaDaAcao(id, "mudar_plano");
  const opcoes = useQuery({ queryKey: ["plataforma", "empresa", id, "mudar-plano"], queryFn: () => plataforma.opcoesDeMudarPlano(id), retry: false, enabled: empresa !== undefined, staleTime: 0 });
  const [planoId, setPlanoId] = useState<number | null>(null);
  const [ciclo, setCiclo] = useState<CicloDoPainel | null>(null);
  const [motivo, setMotivo] = useState("");
  const [semMotivo, setSemMotivo] = useState(false);
  const [valorMudou, setValorMudou] = useState<string | null>(null);

  const voltar = `/empresas/${id}`;
  const o = opcoes.data;
  // Com ciclo agendado, a tela abre no ciclo agendado (contrato).
  const planoEscolhido = planoId ?? o?.ciclo_agendado?.plano.id ?? o?.atual.plano.id ?? 0;
  const cicloEscolhido: CicloDoPainel = ciclo ?? (o?.ciclo_agendado?.ciclo as CicloDoPainel | undefined) ?? (o?.atual.ciclo as CicloDoPainel | undefined) ?? "mensal";
  const plano = o?.planos.find((p) => p.id === planoEscolhido);

  const simulacao = useQuery({
    queryKey: ["plataforma", "empresa", id, "mudar-plano", "simular", planoEscolhido, cicloEscolhido],
    queryFn: () => plataforma.simularMudancaDePlano(id, { plano_id: planoEscolhido, ciclo: cicloEscolhido }),
    enabled: o !== undefined && plano !== undefined && plano.cabe,
    retry: false,
    staleTime: 0,
  });
  const sim = simulacao.data;

  const enviar = useMutation({
    mutationFn: () => {
      if (!sim) throw new Error("sem simulação");
      return executarComReconfirmacao(() => plataforma.mudarPlano(id, { plano_id: planoEscolhido, ciclo: cicloEscolhido, motivo: motivo.trim(), confirmar_valor_centavos: sim.diferenca_centavos }));
    },
    onSuccess: (r) => concluir(r.empresa, r.mensagem),
    onError: (erro) => {
      if (erro instanceof ErroApi && erro.codigo === "valor_mudou") {
        const novo = Number(erro.detalhes?.diferenca_centavos);
        setValorMudou(Number.isFinite(novo) ? `O valor mudou para ${dinheiro(novo)}. Confira e confirme de novo.` : "O valor mudou. Confira e confirme de novo.");
        void simulacao.refetch();
      }
    },
  });

  if (consulta.isError) return <EstadoDaPagina erro={consulta.error} voltar={voltar} />;
  if (opcoes.isError) return <EstadoDaPagina erro={opcoes.error} voltar={voltar} />;
  if (!empresa || !o) return <EstadoDaPagina voltar={voltar} />;

  const escolher = (alteracao: () => void) => {
    alteracao();
    enviar.reset();
    setValorMudou(null);
  };
  const recusaDaSimulacao = simulacao.isError ? mensagemDoErro(simulacao.error) : null;
  const erroDoMotivo = semMotivo && motivo.trim() === "" ? "Escreva o motivo." : erroDoCampo(enviar.error, "motivo");
  const pedido = valorMudou ?? enviar.error;

  return (
    <FormularioDeAcao
      titulo="Mudar plano"
      apoio={o.resumo || nomeDaEmpresa(empresa)}
      voltar={voltar}
      rotuloDoBotao={rotuloDoBotao(sim?.tipo, plano, cicloEscolhido)}
      pronto={sim !== undefined && !simulacao.isFetching}
      enviando={enviar.isPending}
      erro={pedido}
      aoEnviar={() => {
        if (motivo.trim() === "") return setSemMotivo(true);
        enviar.mutate();
      }}
    >
      <Escolha
        rotulo="Plano"
        opcoes={o.planos.map((p) => ({
          valor: String(p.id),
          titulo: p.nome,
          apoio: p.cabe ? `${p.atual ? "Plano atual · " : ""}${precoNoCiclo(p.preco_centavos[cicloEscolhido], cicloEscolhido, dinheiro)} · ${limitesDoPlano(p.limites)}` : comPonto(p.nao_cabe ?? "Não cabe"),
          desabilitada: !p.cabe,
        }))}
        valor={String(planoEscolhido)}
        aoMudar={(v) => escolher(() => setPlanoId(Number(v)))}
      />
      <div className="wl-field">
        <span className="wl-field__label">Ciclo</span>
        <Escolha
          rotulo="Ciclo"
          opcoes={(["mensal", "anual"] as const).map((c) => ({
            valor: c,
            titulo: ROTULO_DO_CICLO[c],
            apoio: apoioDoCiclo(c, plano, c === o.atual.ciclo),
          }))}
          valor={cicloEscolhido}
          aoMudar={(v) => escolher(() => setCiclo(v as CicloDoPainel))}
        />
      </div>

      {o.ciclo_agendado && <Nota>{o.ciclo_agendado.texto}</Nota>}

      {recusaDaSimulacao && (
        <p role="alert" className="m-0 text-body text-critical-ink">
          {recusaDaSimulacao}
        </p>
      )}
      {sim && (
        <div aria-label="Resumo da mudança">
          <div className="wl-kv">
            <span>Hoje</span>
            <span>{precoNoCiclo(o.atual.preco_contratado_centavos, o.atual.ciclo as CicloDoPainel, dinheiro)}</span>
          </div>
          <div className="wl-kv">
            <span>Depois</span>
            <span>{precoNoCiclo(sim.preco_novo_centavos, cicloEscolhido, dinheiro)}</span>
          </div>
          {sim.fatura_diferenca && (
            <div className="wl-kv">
              <span>Diferença</span>
              <span>
                {dinheiro(sim.fatura_diferenca.valor_centavos)} · vence {dataCurta(sim.fatura_diferenca.vencimento)}
              </span>
            </div>
          )}
        </div>
      )}
      <Nota>{o.aviso}</Nota>
      {sim && sim.mensagem !== o.aviso && <p className="m-0 text-body">{sim.mensagem}</p>}

      <label className="wl-field wl-field--cheio">
        <span className="wl-field__label">Motivo</span>
        <textarea className="wl-input h-auto w-full resize-none pt-3" rows={3} maxLength={500} value={motivo} onChange={(ev) => setMotivo(ev.target.value)} aria-invalid={erroDoMotivo ? true : undefined} />
        <span className={erroDoMotivo ? "wl-field__hint text-critical-ink" : "wl-field__hint"}>{erroDoMotivo ?? "Por que a mudança. Fica na auditoria."}</span>
      </label>
      <Nota>Os administradores recebem um e-mail com a mudança.</Nota>
    </FormularioDeAcao>
  );
}
