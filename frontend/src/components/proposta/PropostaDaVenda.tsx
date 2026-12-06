"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { FileText } from "lucide-react";
import { Button, Icone } from "@/design-system";
import { ErroApi, proposta } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { codigoSemQuebra, dataCurta } from "@/lib/formatos";
import { useTokenDoFragmento } from "@/lib/fragmento";
import { Aviso } from "../acesso/Aviso";
import { PaginaAcesso, Passo } from "../acesso/PaginaAcesso";

// Página pública da proposta da venda (VEN-15, VEN-19, S-15, AUD-05, docs/api/vendas.md), aberta pelo link `/proposta#<token>`.
// Sem login e sem tela de referência: segue o desenho do recibo. O token sai do fragmento, fica só em memória e vai no corpo.

const LINK_VENCIDO = "Este link venceu ou não existe. Peça um novo à locadora.";

const naoAchou = (erro: unknown) => erro instanceof ErroApi && (erro.status === 404 || erro.status === 410);
// 404 e 410 têm o mesmo texto: a API não diz qual dos dois aconteceu (token desconhecido, anulado ou vencido).
const texto = (erro: unknown) => (naoAchou(erro) ? LINK_VENCIDO : mensagemDoErro(erro));

/** Abre o PDF numa aba. A aba nasce no clique (sem bloqueio de pop-up) e recebe a URL quando a API responde. */
function abrirPdf(url: string, aba: Window | null) {
  if (aba) aba.location.href = url;
  else window.location.assign(url);
}

/** Proposta para o cliente final: marca da locadora, primeiro nome, veículo, "vence em" e "Baixar proposta". */
export function PropostaDaVenda() {
  const { pronto, token } = useTokenDoFragmento();

  const consulta = useQuery({ queryKey: ["proposta-publica"], queryFn: () => proposta.consultar({ token: token! }), enabled: token !== null, retry: false, retryOnMount: false, staleTime: Infinity, gcTime: 0 });
  // A URL do PDF vale 15 minutos (AUD-05): cada clique pede uma nova, em vez de reusar a da primeira consulta.
  const baixar = useMutation({
    mutationFn: async (aba: Window | null) => {
      try {
        const r = await proposta.consultar({ token: token! });
        abrirPdf(r.proposta.pdf_url, aba);
      } catch (e) {
        aba?.close();
        throw e;
      }
    },
  });

  if (pronto && token === null) {
    return (
      <PaginaAcesso titulo="Link não encontrado">
        <Aviso tipo="erro">{LINK_VENCIDO}</Aviso>
      </PaginaAcesso>
    );
  }

  if (!pronto || consulta.isPending) {
    return (
      <PaginaAcesso titulo="Proposta de compra">
        <p className="text-body text-ink-muted" aria-busy="true">
          Carregando a proposta…
        </p>
      </PaginaAcesso>
    );
  }

  if (consulta.isError) {
    return (
      <PaginaAcesso titulo={naoAchou(consulta.error) ? "Link não encontrado" : "Proposta de compra"}>
        <Aviso tipo="erro">{texto(consulta.error)}</Aviso>
      </PaginaAcesso>
    );
  }

  const p = consulta.data.proposta;

  function baixarAgora() {
    // O pop-up tem que abrir dentro do clique; `opener = null` impede a aba de voltar à página da proposta.
    const aba = window.open("about:blank", "_blank");
    if (aba) aba.opener = null;
    baixar.mutate(aba);
  }

  return (
    <PaginaAcesso titulo={`Proposta da ${codigoSemQuebra(p.codigo)}`} descricao={`Olá, ${p.cliente_primeiro_nome}. Aqui está a proposta para o veículo ${p.veiculo}.`}>
      <Passo numero={<Icone de={FileText} />} titulo="Proposta">
        <p className="text-body">
          <span className="wl-mono">{codigoSemQuebra(p.codigo)}</span> · {p.veiculo}
        </p>
        {p.vence_em && <p className="text-body">Sem resposta sua, ela vence em {dataCurta(p.vence_em)}.</p>}
        {baixar.isError && <Aviso tipo="erro">{texto(baixar.error)}</Aviso>}
        <div className="grid md:flex">
          <Button type="button" variante="solido" onClick={baixarAgora} disabled={baixar.isPending}>
            {baixar.isPending ? "Abrindo…" : "Baixar proposta"}
          </Button>
        </div>
        <p className="text-caption text-ink-muted">O PDF abre numa nova aba. Se o link da locadora venceu, peça um novo.</p>
      </Passo>
    </PaginaAcesso>
  );
}
