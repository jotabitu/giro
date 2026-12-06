"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { Button } from "@/design-system";
import { ErroApi, proposta } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { codigoSemQuebra, dataCurta } from "@/lib/formatos";
import { useTokenDoFragmento } from "@/lib/fragmento";
import { MARCA_NEUTRA } from "@/lib/marca";
import { useMarcaDaEmpresa } from "@/lib/marca-empresa";
import { Aviso } from "../acesso/Aviso";
import { PaginaAcesso } from "../acesso/PaginaAcesso";

// Página pública da proposta da venda (VEN-15, VEN-19, S-15, AUD-05, docs/api/vendas.md), aberta pelo link `/proposta#<token>`.
// Sem login e sem tela de referência: segue o desenho do recibo. O token sai do fragmento, fica só em memória e vai no corpo.

// Textos da VEN-19 (decisão do dono de 06 dez 2026): dois estados, como na página do recibo. A página não diz por que o link deixou de valer.
const vencido = (erro: unknown) => erro instanceof ErroApi && erro.status === 410;
const naoAchou = (erro: unknown) => erro instanceof ErroApi && erro.status === 404;
const tituloDoErro = (erro: unknown) => (vencido(erro) ? "Link vencido" : naoAchou(erro) ? "Link não encontrado" : "Proposta");
const textoDoVencido = (empresa: string) => `Este link não vale mais. Peça um novo à ${empresa}.`;
const textoDoNaoEncontrado = (empresa: string) => `Confira o endereço ou peça um novo link à ${empresa}.`;
const textoDoErro = (erro: unknown, empresa: string) => (vencido(erro) ? textoDoVencido(empresa) : naoAchou(erro) ? textoDoNaoEncontrado(empresa) : mensagemDoErro(erro));

/** Abre o PDF numa aba. A aba nasce no clique (sem bloqueio de pop-up) e recebe a URL quando a API responde. */
function abrirPdf(url: string, aba: Window | null) {
  if (aba) aba.location.href = url;
  else window.location.assign(url);
}

/** Proposta para o cliente final: marca da locadora, primeiro nome, veículo, validade e "Baixar proposta". */
export function PropostaDaVenda() {
  const { pronto, token } = useTokenDoFragmento();
  // Sem a marca carregada (ou sem empresa no host), o texto fala "sua locadora" em vez do nome neutro.
  const marcaDaEmpresa = useMarcaDaEmpresa();
  const marca = { nome: marcaDaEmpresa.nome === MARCA_NEUTRA.nome ? "sua locadora" : marcaDaEmpresa.nome };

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
        <Aviso tipo="erro">{textoDoNaoEncontrado(marca.nome)}</Aviso>
      </PaginaAcesso>
    );
  }

  if (!pronto || consulta.isPending) {
    return (
      <PaginaAcesso titulo="Proposta">
        <p className="text-body text-ink-muted" aria-busy="true">
          Carregando a proposta…
        </p>
      </PaginaAcesso>
    );
  }

  if (consulta.isError) {
    return (
      <PaginaAcesso titulo={tituloDoErro(consulta.error)}>
        <Aviso tipo="erro">{textoDoErro(consulta.error, marca.nome)}</Aviso>
      </PaginaAcesso>
    );
  }

  const p = consulta.data.proposta;
  const empresa = consulta.data.empresa.nome_exibicao;

  function baixarAgora() {
    // O pop-up tem que abrir dentro do clique; `opener = null` impede a aba de voltar à página da proposta.
    const aba = window.open("about:blank", "_blank");
    if (aba) aba.opener = null;
    baixar.mutate(aba);
  }

  return (
    <PaginaAcesso titulo={`Proposta ${codigoSemQuebra(p.codigo)}`} descricao={`Olá, ${p.cliente_primeiro_nome}. Aqui está a proposta para o veículo ${p.veiculo}.`}>
      <section className="wl-panel flex flex-col gap-4">
        <p className="text-body">
          {p.cliente_primeiro_nome} · {p.veiculo}
        </p>
        {p.vence_em && <p className="text-body">Esta proposta vale até {dataCurta(p.vence_em)}.</p>}
        {baixar.isError && <Aviso tipo="erro">{textoDoErro(baixar.error, empresa)}</Aviso>}
        <div className="grid md:flex">
          <Button type="button" variante="solido" onClick={baixarAgora} disabled={baixar.isPending}>
            {baixar.isPending ? "Abrindo…" : "Baixar proposta"}
          </Button>
        </div>
        <p className="text-caption text-ink-muted">O PDF abre numa nova aba. Se este link vencer, peça um novo à {empresa}.</p>
      </section>
    </PaginaAcesso>
  );
}
