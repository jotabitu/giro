"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bike, Car, User } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { BarraDeAcoes, CampoDeDinheiro, Aviso, Button, Escolha, Icone, StatusBadge, TextField, Valores, useBlocoVisivel } from "@/design-system";
import { LinkCopiado, useCopiarLink } from "@/components/comum/LinkParaCopiar";
import { EscolherCliente, EscolherVeiculo } from "@/components/locacoes/SeletoresDaLocacao";
import { ErroApi, vendas, veiculos, type FormaDaVenda, type PropostaDaVenda, type Veiculo, type VendaDetalhe } from "@/lib/api";
import { CONDICOES_VAZIAS, PARCELAMENTO_VAZIO, comoCompra, compraSimulada, condicoesDaVenda, condicoesParaCorpo, parcelamentoConfirmado, parcelamentoDaVenda, parcelamentoParaCorpo, parcelamentoSimulado, precoDigitado, type CondicoesDigitadas, type ModalidadeDaVenda } from "@/lib/compra-da-venda";
import { campoDoErro, mensagemDoErro } from "@/lib/erros";
import { celular, dinheiro, km, mascaraCelular, placa, soDigitos } from "@/lib/formatos";
import { atualizarVendas, campoDoPct, comPorcento, dataDaProposta, FORMAS, linhasDoResumo, linhasDoResumoDaCompra, linkDoWhatsApp, pctComDuasCasas, pctDoCampo, pctTexto, tomDaVenda } from "@/lib/vendas";
import { ApagarDadosDoInteressado, type AvisoDosDados } from "./ApagarDados";
import { AssinaturaDaVenda, DocumentosDaVenda, Painel, TransferenciaDaVenda } from "./AssinaturaDaVenda";
import { TrocarVendedor } from "./TrocarVendedor";
import { DetalheDaVendaDaLocacao } from "./VendaDaLocacao";
import { CondicoesDaCompra } from "./CondicoesDaCompra";
import { ConfirmarJuros } from "./ConfirmarJuros";
import { GerarLocacao } from "./GerarLocacao";
import { AvisoDeAssumir, useAssumirVenda } from "./AssumirVenda";
import { PerderVenda, RespostaDoCliente, SAI_DAS_ABERTAS } from "./DialogosDaVenda";

// Referência: docs/telas/html/Venda-Desktop.dc.html e Venda-Mobile.dc.html (T-503; VEN-01 a VEN-04, VEN-10, VEN-13 a VEN-19).
// Fase 1a da T-502: o passo 1 · Negócio (simular, criar, editar, enviar, pedir aprovação, registrar resposta, marcar como
// perdida). Preço final, desconto em reais, saldo, parcelas, comissão e "precisa do gerente" vêm do `simular`; o que a
// pessoa pode fazer vem em `acoes`. Fase 1b: os passos 2 · Documentos e 3 · Assinatura, a conclusão e a transferência
// (AssinaturaDaVenda). Fase 1c: o texto do envio (com e sem e-mail, VEN-19) e o "Copiar link" da proposta (VEN-15, S-15).
// A troca (VEN-05) é da fase 2.

/** VEN-15: o que acontece depois da assinatura, como a tela de referência diz. */
const NOTA_DA_CONCLUSAO = "Depois de assinada e com a entrada paga, a venda gera as parcelas em Contas a receber, lança a comissão e tira o veículo da frota de locação.";
const AJUDA_DO_INTERESSADO = "O CPF é pedido para enviar a proposta, e o cadastro completo, na etapa Documentos.";

type Formulario = {
  forma: FormaDaVenda | "";
  desconto: string;
  /** VEN-02 (T-545): o preço final digitado e qual dos dois campos foi o último; só o último vai para a API, e o outro vem dela. */
  precoFinal: string;
  ultimo: "percentual" | "preco_final";
  /** VEN-04 (T-544): periodicidade, parcelas, entrada, juros e modo da entrada + parcelas da venda normal. */
  parcelamento: CondicoesDigitadas;
  /** VEN-29: a modalidade escolhida; na `locacao_compra`, as condições tomam o lugar do pagamento. */
  modalidade: ModalidadeDaVenda;
  compra: CondicoesDigitadas;
  /** VEN-01: o preço de tabela digitado, só quando o veículo não tem valor de venda. */
  precoTabela: string;
  /** VEN-30 e VEN-04: "Entendo e confirmo os juros", só para os juros acima de 1% ao mês. */
  confirmaJuros: boolean;
};
type Cliente = { id: number; nome: string; detalhe?: string };
type Acao = "interessado" | "enviar" | "pedir_aprovacao" | "salvar";

function useAtraso<T>(valor: T, ms = 300): T {
  const [atrasado, setAtrasado] = useState(valor);
  useEffect(() => {
    const t = setTimeout(() => setAtrasado(valor), ms);
    return () => clearTimeout(t);
  }, [valor, ms]);
  return atrasado;
}

const formaValida = (f: string | undefined): FormaDaVenda | "" => (f === "a_vista" || f === "entrada_parcelas" ? f : "");

export function formularioDaVenda(v?: VendaDetalhe): Formulario {
  const c = v?.calculo;
  const forma = formaValida(c?.forma ?? v?.forma);
  return {
    forma,
    desconto: campoDoPct(c?.desconto_pct),
    // VEN-02 (T-545): a venda gravada com o preço final digitado reabre com ele, exato.
    precoFinal: c?.desconto_por === "preco_final" ? dinheiro(c.preco_final_centavos) : "",
    ultimo: c?.desconto_por === "preco_final" ? "preco_final" : "percentual",
    // VEN-04 (T-544): a entrada + parcelas com as condições da VEN-30; a venda de antes volta mensal, em modo Calcular.
    parcelamento: forma === "entrada_parcelas" ? parcelamentoDaVenda(v) : PARCELAMENTO_VAZIO,
    modalidade: v?.modalidade === "locacao_compra" ? "locacao_compra" : "venda",
    compra: condicoesDaVenda(v),
    precoTabela: v && !v.preco_tabela_travado && c?.preco_tabela_centavos != null ? dinheiro(c.preco_tabela_centavos) : "",
    // VEN-30: a confirmação gravada vale enquanto os juros forem os mesmos; editar os juros a limpa (ver `editarCompra`).
    confirmaJuros: parcelamentoConfirmado(v) || !!(v?.condicoes_compra as { juros_confirmados?: unknown } | null | undefined)?.juros_confirmados,
  };
}

/**
 * VEN-29: a seção "Modalidade", como a API manda (some com a LOC-18 desligada). A escolha fica gravada na venda, com as
 * condições da compra no lugar do pagamento. Na venda que já existe, só aparece com `acoes.mudar_modalidade`.
 */
function Modalidade({ valor, aoMudar, desabilitado, existente }: { valor: ModalidadeDaVenda; aoMudar: (m: ModalidadeDaVenda) => void; desabilitado: boolean; existente: boolean }) {
  const consulta = useQuery({ queryKey: ["vendas-modalidades"], queryFn: () => vendas.modalidades(), retry: false });
  const m = consulta.data;
  // A venda que já existe mostra a seção pela ação do detalhe, e não por aqui (a chave desligada ainda deixa voltar à venda normal).
  if (!m || (!existente && !m.mostrar)) return null;
  const opcoes = m.opcoes.length > 0 ? m.opcoes : [{ valor: "venda", rotulo: "Venda normal", ajuda: "Proposta, assinatura e pagamento da venda." }];
  return (
    <Painel titulo={m.titulo}>
      <Escolha rotulo={m.titulo} opcoes={opcoes.map((o) => ({ valor: o.valor, titulo: o.rotulo, apoio: o.ajuda }))} valor={valor} aoMudar={(v) => aoMudar(v as ModalidadeDaVenda)} desabilitado={desabilitado} />
    </Painel>
  );
}

/** VEN-02 (T-545): só o último campo digitado vai, o percentual ou o preço final; a API devolve o outro. */
export function descontoDoFormulario(f: Pick<Formulario, "desconto" | "precoFinal" | "ultimo">): { desconto_pct: string } | { preco_final_centavos: number | null } {
  const preco = f.ultimo === "preco_final" ? precoDigitado(f.precoFinal) : null;
  return preco != null ? { preco_final_centavos: preco } : { desconto_pct: pctDoCampo(f.desconto) };
}

/** O que se digitou, no formato da API. Nenhuma conta: entrada em centavos e desconto com 2 casas. */
export function propostaDoFormulario(f: Formulario, gravada: ModalidadeDaVenda = "venda"): PropostaDaVenda {
  if (f.modalidade === "locacao_compra") return { modalidade: "locacao_compra", ...descontoDoFormulario(f), condicoes_compra: condicoesParaCorpo(f.compra) };
  const p: PropostaDaVenda = { forma: f.forma, ...descontoDoFormulario(f) };
  // Voltar da locação com compra para a venda normal: a API pede a modalidade explícita no PATCH.
  if (gravada !== "venda") p.modalidade = "venda";
  // VEN-04 (T-544): a entrada + parcelas vai em `parcelamento`; à vista não manda nada (a API limpa o que havia).
  if (f.forma === "entrada_parcelas") p.parcelamento = parcelamentoParaCorpo(f.parcelamento);
  return p;
}

function Cartao({ icone, titulo, detalhe, acao }: { icone: typeof User; titulo: ReactNode; detalhe?: ReactNode; acao?: ReactNode }) {
  return (
    <div className="flex items-center gap-3 rounded-lg bg-surface-sunken p-3">
      <span aria-hidden="true" className="grid h-[52px] w-[52px] shrink-0 place-items-center rounded-md bg-surface text-ink-muted">
        <Icone de={icone} />
      </span>
      <div className="min-w-0 flex-1">
        <div className="truncate text-body font-medium">{titulo}</div>
        {detalhe && <div className="text-caption text-ink-muted">{detalhe}</div>}
      </div>
      {acao}
    </div>
  );
}

/**
 * O passo em que a venda está, pelo que a API mandou: com contrato, entrada ou já vendida, 3 · Assinatura; com o bloco
 * `documentos` (proposta com cliente e sem contrato), 2 · Documentos; senão, 1 · Negócio.
 */
export function passoDaVenda(v?: VendaDetalhe): 0 | 1 | 2 {
  if (!v) return 0;
  if (v.contrato || v.conta_entrada || v.status === "vendida" || v.locacao) return 2;
  return v.documentos ? 1 : 0;
}

function Passos({ atual, compra }: { atual: number; compra: boolean }) {
  // VEN-29: na locação com compra, "Locação" ocupa o lugar de "Assinatura".
  const passos = ["1 · Negócio", "2 · Documentos", compra ? "3 · Locação" : "3 · Assinatura"];
  return (
    <ol className="m-0 flex list-none flex-wrap gap-2 p-0" aria-label="Etapas da venda">
      {passos.map((p, i) => (
        <li key={p} aria-current={i === atual ? "step" : undefined} className={`wl-badge ${i === atual ? "wl-badge--solid" : "wl-badge--surface"}`}>
          {p}
        </li>
      ))}
    </ol>
  );
}

/** A venda: `id` abre a que existe; sem `id`, a Nova venda. */
export function TelaDaVenda({ id, veiculoInicial }: { id?: number; veiculoInicial?: number }) {
  // O aviso de "Apagar dados do interessado" e o texto do envio da proposta ficam aqui: a venda recarrega e o formulário remonta.
  const [aviso, setAviso] = useState<(AvisoDosDados & { vendaId: number }) | null>(null);
  const venda = useQuery({ queryKey: ["venda", id], queryFn: () => vendas.obter(id ?? 0), enabled: !!id, retry: false });
  if (id) {
    if (venda.isPending)
      return (
        <p className="text-body text-ink-muted" aria-busy="true">
          Carregando a venda…
        </p>
      );
    if (venda.isError)
      return (
        <p role="alert" className="text-body">
          {mensagemDoErro(venda.error)}
        </p>
      );
    const v = venda.data;
    // VEN-29: a venda da locação com compra segue a locação; não tem etapas nem ações.
    // Desde a T-543 a negociação tem `modalidade`; a venda que nasceu na retirada da locação tem `origem = locacao_compra`.
    if (v.origem === "locacao_compra") return <DetalheDaVendaDaLocacao venda={v} />;
    return (
      <FormularioDaVenda
        key={`${v.id}-${v.status}-${v.ultimo_contato_em ?? ""}-${v.interessado?.celular ?? ""}-${v.locacao?.id ?? ""}`}
        venda={v}
        avisoDosDados={aviso?.vendaId === v.id ? aviso : null}
        aoAvisarDosDados={(a) => setAviso({ ...a, vendaId: v.id })}
      />
    );
  }
  return <FormularioDaVenda veiculoInicial={veiculoInicial} />;
}

export function FormularioDaVenda({ venda, veiculoInicial, avisoDosDados, aoAvisarDosDados }: { venda?: VendaDetalhe; veiculoInicial?: number; avisoDosDados?: AvisoDosDados | null; aoAvisarDosDados?: (a: AvisoDosDados) => void }) {
  const router = useRouter();
  const cliente = useQueryClient();
  const blocos = useBlocoVisivel();
  const nova = !venda;
  const assumir = useAssumirVenda();
  const editavel = nova || venda.acoes.editar;

  const [veiculo, setVeiculo] = useState<Veiculo | null>(null);
  const [comprador, setComprador] = useState<Cliente | null>(venda?.cliente ? { id: venda.cliente.id, nome: venda.cliente.nome } : null);
  const [semCadastro, setSemCadastro] = useState(!!venda?.interessado && !venda.cliente);
  const [interessado, setInteressado] = useState({ nome: venda?.interessado?.nome ?? "", celular: venda?.interessado?.celular ? celular(venda.interessado.celular) : "" });
  const [form, setForm] = useState<Formulario>(() => formularioDaVenda(venda));
  const [escolhendo, setEscolhendo] = useState<"veiculo" | "cliente" | null>(null);
  const [dialogo, setDialogo] = useState<"resposta" | "perder" | "apagar" | "trocar" | null>(null);
  // VEN-28, AUD-06: sem cadastro e sem celular, os dados do interessado foram apagados.
  const anonimizada = !!venda && !venda.cliente && !!venda.interessado && !venda.interessado.celular;
  const janelaDosDados = venda?.acoes.apagar_dados_interessado.permitido ? venda.acoes.apagar_dados_interessado.janela : null;
  // VEN-28: "Trocar vendedor" só com `acoes.trocar_vendedor.permitido`; a janela vem no detalhe.
  const janelaDaTroca = venda?.acoes.trocar_vendedor.permitido ? venda.acoes.trocar_vendedor.janela : null;

  // `?veiculo=`: a venda começa com o veículo da ficha.
  const inicial = useQuery({ queryKey: ["veiculo", veiculoInicial], queryFn: () => veiculos.obter(veiculoInicial ?? 0), enabled: nova && !!veiculoInicial, retry: false });
  useEffect(() => {
    if (inicial.data && !veiculo) setVeiculo(inicial.data as Veiculo);
  }, [inicial.data, veiculo]);

  const veiculoId = venda?.veiculo.id ?? veiculo?.id;
  const gravada: ModalidadeDaVenda = venda?.modalidade === "locacao_compra" ? "locacao_compra" : "venda";
  const compraNaVenda = form.modalidade === "locacao_compra";
  // VEN-01: o preço de tabela só vai quando foi digitado (o campo só abre sem valor de venda no veículo).
  const proposta = useMemo(() => ({ ...propostaDoFormulario(form, gravada), ...(form.precoTabela ? { preco_tabela_centavos: precoDigitado(form.precoTabela) } : {}) }), [form, gravada]);
  const corpo = editavel && veiculoId ? JSON.stringify({ ...proposta, ...(venda ? { venda_id: venda.id } : { veiculo_id: veiculoId }) }) : null;
  const corpoAtrasado = useAtraso(corpo);
  const simulacao = useQuery({
    queryKey: ["venda-simulacao", corpoAtrasado],
    queryFn: () => vendas.simular(JSON.parse(corpoAtrasado ?? "{}") as Parameters<typeof vendas.simular>[0]),
    enabled: !!corpoAtrasado,
    placeholderData: (a) => a,
    retry: false,
  });
  const calculo = editavel ? (simulacao.data ?? venda?.calculo ?? null) : (venda?.calculo ?? null);
  // VEN-04 (T-544): a entrada + parcelas da venda normal chega em `calculo.parcelamento`; a tela a lê como as condições da compra.
  const parcelamento = compraNaVenda ? null : parcelamentoSimulado(calculo);
  const compra = compraNaVenda ? compraSimulada(calculo) : parcelamento ? comoCompra(parcelamento) : null;
  // VEN-01: `travado` quando o preço veio do veículo; sem ele, quem edita a venda digita o preço (a API confere quem pode).
  const travado = simulacao.data?.preco_tabela_travado ?? venda?.preco_tabela_travado ?? true;
  const digitavel = editavel && !travado;
  // O aviso some quando a API devolve o preço (venda gravada com ele) ou quando ele está digitado.
  const temPreco = venda?.calculo?.preco_tabela_centavos != null || !!form.precoTabela;
  const avisoDoPreco = editavel && !temPreco ? (simulacao.data?.aviso_preco ?? null) : null;
  const precisaGerente = !!calculo?.precisa_aprovacao;
  const dicaDoDesconto = `Acima de ${pctTexto(calculo?.limite_desconto_pct ?? "5")} precisa do gerente`;

  const quem = semCadastro ? { interessado: { nome: interessado.nome.trim(), celular: soDigitos(interessado.celular) } } : { cliente_id: comprador?.id ?? null };
  // VEN-30 e VEN-04: a confirmação dos juros acima de 1% só pesa quando a API a pede (a caixa só aparece então).
  const confirma = form.confirmaJuros;
  // Os erros da simulação nas condições só aparecem depois de tocar no campo ou de tentar gravar/enviar.
  const [tentou, setTentou] = useState(false);
  const [foco, setFoco] = useState<"desconto" | "preco" | null>(null);
  const executar = useMutation({
    mutationFn: async (acao: Acao): Promise<{ venda: VendaDetalhe; texto?: string | null }> => {
      setTentou(true);
      if (nova) {
        // VEN-19: com `enviar`, a criação devolve o mesmo texto do envio; nas outras ações, nulo.
        const criada = await vendas.criar({ veiculo_id: veiculoId ?? 0, ...quem, ...proposta, ...(confirma ? { confirmar_juros: true } : {}), acao: acao === "salvar" ? "interessado" : acao });
        return { venda: criada, texto: criada.texto };
      }
      const id = venda.id;
      if (acao === "pedir_aprovacao") {
        // O desconto acima do limite vai só pelo pedido; o resto da proposta grava antes.
        const { desconto_pct, preco_final_centavos, ...resto } = proposta;
        const desconto = preco_final_centavos != null ? { preco_final_centavos } : { desconto_pct: desconto_pct ?? "0" };
        await vendas.editar(id, { ...quem, ...resto });
        return { venda: confirma ? await vendas.pedirAprovacao(id, desconto, undefined, true) : await vendas.pedirAprovacao(id, desconto) };
      }
      const salva = await vendas.editar(id, { ...quem, ...proposta });
      if (acao === "enviar") return confirma ? await vendas.enviar(id, true) : await vendas.enviar(id);
      return { venda: salva };
    },
    onSuccess: async ({ venda: v, texto }) => {
      // VEN-19: o texto do envio vem pronto da API (com e-mail, ou "Copie o link e envie para ele"). O envio muda o último
      // contato e remonta o formulário, então o texto sobe para a tela da venda, como o aviso dos dados.
      if (texto) aoAvisarDosDados?.({ tom: "info", texto });
      await atualizarVendas(cliente);
      if (nova) router.replace(`/vendas/${v.id}`);
    },
  });

  const link = useCopiarLink(() => vendas.copiarLinkDaProposta(venda?.id ?? 0));

  const erroSim = (campo: string) => simulacao.data?.erros?.[campo]?.[0];
  const erro = (campo: string) => campoDoErro(executar.error, campo) ?? erroSim(campo);
  const camposDaTela = ["cliente_id", "interessado", "desconto_pct", "preco_final_centavos","forma", "veiculo_id", "preco_tabela_centavos", "modalidade", "parcelamento", "entrada_centavos", "num_parcelas"];
  const erroGeral = executar.isError && !camposDaTela.some((c) => campoDoErro(executar.error, c)) && !(executar.error instanceof ErroApi && Object.keys(executar.error.campos ?? {}).some((c) => c.startsWith("condicoes_compra") || c.startsWith("parcelamento"))) ? executar.error : null;
  const ocupado = executar.isPending;
  const definir = (parte: Partial<Formulario>) => {
    executar.reset();
    link.limpar();
    setForm((f) => ({ ...f, ...parte }));
  };

  // VEN-29: mudar a modalidade limpa as condições (ou o pagamento) e mantém veículo, cliente, preço de tabela e desconto.
  const trocarModalidade = (m: ModalidadeDaVenda) => {
    if (m === form.modalidade) return;
    executar.reset();
    link.limpar();
    setForm((f) => ({ ...f, modalidade: m, forma: "", parcelamento: PARCELAMENTO_VAZIO, compra: CONDICOES_VAZIAS, confirmaJuros: false }));
  };
  // VEN-04 (T-544): mudar a forma limpa o parcelamento e a confirmação dos juros; ao voltar, os campos começam vazios, com os juros em 0,00%.
  const trocarForma = (forma: FormaDaVenda) => {
    if (forma === form.forma) return;
    executar.reset();
    link.limpar();
    setForm((f) => ({ ...f, forma, parcelamento: PARCELAMENTO_VAZIO, confirmaJuros: false }));
  };
  const editarParcelamento = (parte: Partial<CondicoesDigitadas>) => {
    executar.reset();
    link.limpar();
    setForm((f) => ({ ...f, parcelamento: { ...f.parcelamento, ...parte }, confirmaJuros: false }));
  };
  const editarCompra = (parte: Partial<CondicoesDigitadas>) => {
    executar.reset();
    link.limpar();
    setForm((f) => ({ ...f, compra: { ...f.compra, ...parte }, confirmaJuros: false }));
  };
  const aprovacao = venda?.aprovacao;
  const enviadaEm = dataDaProposta(venda?.proposta_enviada_em);
  const venceEm = dataDaProposta(venda?.proposta_vence_em);
  const titulo = nova ? "Nova venda" : `${venda.codigo} · ${venda.comprador_nome}`;

  // VEN-01: o preço de tabela. Travado quando veio do veículo; aberto, com quem o digitou, quando a venda o digitou.
  const textoDoPrecoDeTabela = venda?.preco_tabela_aumentado_texto ?? venda?.preco_tabela_digitado_texto ?? undefined;
  const campoPreco = digitavel ? (
    <CampoDeDinheiro
      prefixo
      cheio
      rotulo="Preço de tabela"
      placeholder="R$ 0,00"
      value={form.precoTabela}
      onChange={(e) => definir({ precoTabela: e.target.value })}
      dica={textoDoPrecoDeTabela}
      erro={erro("preco_tabela_centavos")}
    />
  ) : (
    <TextField cheio rotulo="Preço de tabela" value={calculo?.preco_tabela_centavos != null ? dinheiro(calculo.preco_tabela_centavos) : ""} readOnly disabled dica={textoDoPrecoDeTabela} />
  );
  // VEN-02 (T-545): "Desconto (%)" e "Preço final" são ligados. Vale o último digitado; o outro mostra o que a API devolveu
  // (a tela não faz conta). Com o foco num campo, ele mostra o que se digita.
  const doDesconto = foco === "desconto" || form.ultimo === "percentual";
  const doPreco = foco === "preco" || form.ultimo === "preco_final";
  const textoDoDesconto = doDesconto || !calculo ? form.desconto : pctComDuasCasas(calculo.desconto_pct);
  const textoDoPreco = doPreco ? form.precoFinal : calculo ? dinheiro(calculo.preco_final_centavos) : "";
  const campoDesconto = (
    <>
      <TextField
        cheio
        rotulo="Desconto (%)"
        inputMode="decimal"
        value={textoDoDesconto}
        disabled={!editavel}
        onChange={(e) => definir({ desconto: e.target.value, ultimo: "percentual" })}
        onFocus={() => {
          setFoco("desconto");
          if (!doDesconto || form.ultimo !== "percentual") definir({ desconto: textoDoDesconto.replace("%", "") });
          else definir({ desconto: form.desconto.replace("%", "") });
        }}
        onBlur={() => {
          setFoco(null);
          if (form.ultimo === "percentual") definir({ desconto: comPorcento(form.desconto) });
        }}
        dica={editavel ? dicaDoDesconto : undefined}
        // Acima do limite (a API diz em `precisa_aprovacao`), a dica fica crítica, como na referência.
        erro={erro("desconto_pct") ?? (editavel && precisaGerente ? dicaDoDesconto : undefined)}
      />
      <CampoDeDinheiro
        prefixo
        cheio
        rotulo="Preço final"
        placeholder="R$ 0,00"
        value={textoDoPreco}
        disabled={!editavel}
        onChange={(e) => definir(e.target.value.trim() === "" ? { precoFinal: "", desconto: "", ultimo: "percentual" } : { precoFinal: e.target.value, ultimo: "preco_final" })}
        onFocus={() => {
          setFoco("preco");
          if (!doPreco || form.ultimo !== "preco_final") definir({ precoFinal: textoDoPreco });
        }}
        onBlur={() => setFoco(null)}
        dica={editavel ? "Vale o último campo que você digitar" : undefined}
        erro={erro("preco_final_centavos")}
      />
    </>
  );

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
        <div className="flex min-w-0 flex-col gap-3">
          <nav aria-label="Caminho" className="text-caption text-ink-muted">
            <Link href="/vendas" className="text-ink-muted">
              Vendas
            </Link>{" "}
            / {nova ? "Nova" : venda.codigo}
          </nav>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="m-0 text-title md:text-display">{titulo}</h1>
            {venda && <StatusBadge tom={tomDaVenda(venda.status)}>{venda.situacao_texto}</StatusBadge>}
            {venda && compraNaVenda && (
              <StatusBadge tom="info" compacto>
                {venda.tipo_contrato_rotulo}
              </StatusBadge>
            )}
          </div>
        </div>
        <Passos atual={passoDaVenda(venda)} compra={compraNaVenda} />
      </header>

      {aprovacao?.texto && <Aviso tom={aprovacao.situacao === "recusado" ? "critico" : "info"}>{aprovacao.texto}</Aviso>}
      {avisoDosDados && <Aviso tom={avisoDosDados.tom}>{avisoDosDados.texto}</Aviso>}
      {/* VEN-19: o texto do envio fica na tela ao recarregar; logo depois de enviar, o aviso acima já traz o mesmo texto. */}
      {!avisoDosDados && venda?.envio_texto && <Aviso tom="info">{venda.envio_texto}</Aviso>}
      {venda?.status === "perdida" && venda.motivo_perda && <Aviso tom="info">Motivo da perda: {venda.motivo_perda}</Aviso>}

      <div className="flex flex-col gap-6 lg:flex-row lg:items-start">
        <div className="flex min-w-0 flex-col gap-6 lg:flex-[999_1_560px]">
          {(nova || venda?.acoes.mudar_modalidade) && <Modalidade valor={form.modalidade} aoMudar={trocarModalidade} desabilitado={!editavel} existente={!nova} />}
          {avisoDoPreco && <Aviso tom="atencao">{avisoDoPreco}</Aviso>}
          <Painel titulo="Veículo e cliente">
            {nova ? (
              <Cartao
                icone={veiculo?.tipo_veiculo === "carro" ? Car : Bike}
                titulo={veiculo ? `${veiculo.marca} ${veiculo.modelo}` : <span className="font-normal text-ink-muted">Nenhum veículo escolhido</span>}
                detalhe={veiculo ? <span className="wl-mono">{`${placa(veiculo.placa)} · ${km(veiculo.km_atual)}`}</span> : undefined}
                acao={
                  <Button compacto onClick={() => setEscolhendo("veiculo")} aria-label="Veículo: escolher">
                    {veiculo ? "Trocar" : "Escolher"}
                  </Button>
                }
              />
            ) : (
              <Cartao icone={Bike} titulo={venda.veiculo.modelo} detalhe={<span className="wl-mono">{placa(venda.veiculo.placa)}</span>} />
            )}
            {erro("veiculo_id") && <p className="m-0 text-caption text-critical-ink">{erro("veiculo_id")}</p>}

            {anonimizada ? (
              <Valores linhas={[{ rotulo: "Cliente", valor: venda.comprador_nome }]} />
            ) : semCadastro ? (
              <div className="flex flex-col gap-3 rounded-lg bg-surface-sunken p-3">
                <div className="grid gap-3 md:grid-cols-2">
                  <TextField cheio rotulo="Nome" value={interessado.nome} disabled={!editavel} onChange={(e) => setInteressado((i) => ({ ...i, nome: e.target.value }))} erro={erro("interessado")} />
                  <TextField cheio rotulo="Celular" inputMode="tel" value={interessado.celular} disabled={!editavel} onChange={(e) => setInteressado((i) => ({ ...i, celular: mascaraCelular(e.target.value) }))} />
                </div>
                <p className="m-0 text-caption text-ink-muted">{AJUDA_DO_INTERESSADO}</p>
                <div className="flex flex-wrap gap-2">
                  {editavel && (
                    <Button compacto onClick={() => setEscolhendo("cliente")}>
                      Escolher cliente com cadastro
                    </Button>
                  )}
                  {!nova && venda.interessado && (
                    <a href={linkDoWhatsApp(venda.interessado.celular)} target="_blank" rel="noreferrer" className="wl-btn wl-btn--sm">
                      Chamar no WhatsApp
                    </a>
                  )}
                </div>
              </div>
            ) : (
              <>
                <Cartao
                  icone={User}
                  titulo={comprador ? comprador.nome : <span className="font-normal text-ink-muted">Nenhum cliente escolhido</span>}
                  detalhe={comprador?.detalhe}
                  acao={
                    editavel ? (
                      <Button compacto onClick={() => setEscolhendo("cliente")} aria-label="Cliente: escolher">
                        {comprador ? "Trocar" : "Escolher"}
                      </Button>
                    ) : undefined
                  }
                />
                {nova && (
                  <div>
                    <Button
                      compacto
                      variante="quieto"
                      onClick={() => {
                        executar.reset();
                        setSemCadastro(true);
                      }}
                    >
                      Cliente sem cadastro: só nome e celular
                    </Button>
                  </div>
                )}
              </>
            )}
            {erro("cliente_id") && <p className="m-0 text-caption text-critical-ink">{erro("cliente_id")}</p>}
            {venda?.origem_site && (
              <Valores
                linhas={[
                  ...(venda.nome_no_site ? [{ rotulo: "Nome no site", valor: venda.nome_no_site }] : []),
                  { rotulo: "Origem", valor: `Site · ${venda.origem_site.texto}` },
                  { rotulo: "Vendedor", valor: venda.vendedor?.nome ?? "Sem vendedor" },
                ]}
              />
            )}
            {venda && !venda.origem_site && janelaDaTroca && <Valores linhas={[{ rotulo: "Vendedor", valor: venda.vendedor?.nome ?? "Sem vendedor" }]} />}
            {janelaDaTroca && (
              <div>
                <Button compacto variante="quieto" disabled={ocupado} onClick={() => setDialogo("trocar")}>
                  Trocar vendedor
                </Button>
              </div>
            )}
            {/* VEN-28: a venda do site sem vendedor. A API manda `acoes.assumir.permitido`; no 409 a tela mostra a mensagem e recarrega. */}
            <AvisoDeAssumir erro={assumir.erro} />
            {venda?.acoes.assumir.permitido && (
              <div>
                <Button variante="solido" disabled={assumir.ocupado} onClick={() => assumir.assumir(venda.id)}>
                  Assumir
                </Button>
              </div>
            )}
          </Painel>

          {compraNaVenda ? (
            <CondicoesDaCompra c={form.compra} editavel={editavel} compra={compra} erro={erro} enviou={tentou} aoEditar={editarCompra}precoDeTabela={campoPreco} desconto={campoDesconto} />
          ) : (
            <Painel titulo="Pagamento">
              <Escolha rotulo="Forma de pagamento" opcoes={FORMAS} valor={form.forma} aoMudar={(f) => trocarForma(f as FormaDaVenda)} desabilitado={!editavel} />
              {erro("forma") && <p className="m-0 text-caption text-critical-ink">{erro("forma")}</p>}
              {form.forma === "entrada_parcelas" ? (
                <CondicoesDaCompra naVenda c={form.parcelamento} editavel={editavel} compra={compra} erro={erro} enviou={tentou} aoEditar={editarParcelamento}precoDeTabela={campoPreco} desconto={campoDesconto} />
              ) : (
                <div className="grid gap-3 md:grid-cols-3">
                  {campoPreco}
                  {campoDesconto}
                </div>
              )}
              {erro("parcelamento") && <p className="m-0 text-caption text-critical-ink">{erro("parcelamento")}</p>}
            </Painel>
          )}
          {venda && (
            <>
              <DocumentosDaVenda venda={venda} />
              <AssinaturaDaVenda venda={venda} />
              {venda.modalidade === "locacao_compra" && <GerarLocacao venda={venda} confirmarJuros={form.confirmaJuros} />}
              <TransferenciaDaVenda venda={venda} />
            </>
          )}
        </div>

        <aside className="flex min-w-0 flex-col gap-6 lg:sticky lg:top-6 lg:flex-[1_1_340px]">
          <Painel titulo="Resumo">
            {calculo ? <Valores linhas={compraNaVenda ? linhasDoResumoDaCompra(calculo, compra, form.compra.periodicidade) : linhasDoResumo(calculo, parcelamento)} /> : <p className="m-0 text-body text-ink-muted">Escolha o veículo para ver o preço.</p>}
            {venda && (enviadaEm || venceEm) && (
              <Valores
                linhas={[
                  ...(enviadaEm ? [{ rotulo: "Enviada em", valor: enviadaEm }] : []),
                  ...(venceEm ? [{ rotulo: "Vence em", valor: venceEm }] : []),
                ]}
              />
            )}
            {editavel && compra && <ConfirmarJuros compra={compra} marcado={form.confirmaJuros} aoMudar={(m) => definir({ confirmaJuros: m })} />}
            {editavel && precisaGerente && <Aviso tom="atencao">Desconto acima de {pctTexto(calculo?.limite_desconto_pct ?? "5")}. O gerente aprova pelo celular.</Aviso>}
            {editavel && calculo?.aviso_preco_tabela && <Aviso tom="info">{calculo.aviso_preco_tabela}</Aviso>}
            {erroGeral && <Aviso tom="critico">{mensagemDoErro(erroGeral)}</Aviso>}
            {link.erro && <Aviso tom="critico">{link.erro}</Aviso>}
            {link.resultado && <LinkCopiado resultado={link.resultado} copiado={!link.falhouACopia} aviso="Mande o link só ao cliente." aoFechar={link.limpar} />}
            {simulacao.isError && <Aviso tom="critico">{mensagemDoErro(simulacao.error)}</Aviso>}

            <BotoesDaVenda
              venda={venda}
              semCadastro={semCadastro}
              precisaGerente={precisaGerente}
              ocupado={ocupado}
              blocoRef={nova ? blocos.ref() : undefined}
              aoExecutar={(a) => executar.mutate(a)}
              aoCopiarLink={link.copiar}
              aoResponder={() => setDialogo("resposta")}
              aoPerder={() => setDialogo("perder")}
              aoApagarDados={janelaDosDados ? () => setDialogo("apagar") : undefined}
            />
            {/* VEN-19: o vendedor não marca como perdida a venda com a entrada paga; a API manda o porquê. */}
            {venda && !venda.acoes.perder && venda.perder_texto && venda.perder_texto !== SAI_DAS_ABERTAS && <p className="m-0 text-caption text-ink-muted">{venda.perder_texto}</p>}
            {!compraNaVenda && passoDaVenda(venda) < 2 && venda?.status !== "perdida" && <p className="m-0 text-caption text-ink-muted">{NOTA_DA_CONCLUSAO}</p>}
          </Painel>
        </aside>
      </div>

      {/* Nova venda: Cancelar e o botão principal também ficam na barra, que só aparece quando o bloco de botões do Resumo sai da tela. Na venda que já existe, as ações dependem do estado e ficam só no Resumo. */}
      {!venda && (
        <BarraDeAcoes
          blocos={blocos}
          cancelar={{ href: "/vendas" }}
          principal={
            semCadastro
              ? { rotulo: "Salvar interessado", disabled: ocupado, aoClicar: () => executar.mutate("interessado") }
              : precisaGerente
                ? { rotulo: "Pedir aprovação do gerente", disabled: ocupado, aoClicar: () => executar.mutate("pedir_aprovacao") }
                : { rotulo: "Salvar proposta e enviar ao cliente", disabled: ocupado, aoClicar: () => executar.mutate("enviar") }
          }
        />
      )}

      {escolhendo === "veiculo" && (
        <EscolherVeiculo
          aVenda
          aoFechar={() => setEscolhendo(null)}
          aoEscolher={(v) => {
            executar.reset();
            setVeiculo(v);
            // O preço digitado era de outro veículo (VEN-01): quem escolhe outro recomeça pelo preço dele.
            setForm((f) => ({ ...f, precoTabela: "" }));
            setEscolhendo(null);
          }}
        />
      )}
      {escolhendo === "cliente" && (
        <EscolherCliente
          vazio="Nenhum cliente encontrado. Use Cliente sem cadastro para registrar só o nome e o celular."
          aoFechar={() => setEscolhendo(null)}
          aoEscolher={(c) => {
            executar.reset();
            setComprador({ id: c.id, nome: c.nome, detalhe: `${c.tipo === "pj" ? "CNPJ" : "CPF"} ${c.documento_mascarado}` });
            setSemCadastro(false);
            setEscolhendo(null);
          }}
        />
      )}
      {venda && dialogo === "resposta" && <RespostaDoCliente venda={venda} aoFechar={() => setDialogo(null)} />}
      {venda && dialogo === "perder" && <PerderVenda venda={venda} aoFechar={() => setDialogo(null)} />}
      {venda && dialogo === "trocar" && janelaDaTroca && <TrocarVendedor vendaId={venda.id} janela={janelaDaTroca} aoFechar={() => setDialogo(null)} aoAvisar={(a) => aoAvisarDosDados?.(a)} />}
      {venda && dialogo === "apagar" && janelaDosDados && (
        <ApagarDadosDoInteressado vendaId={venda.id} janela={janelaDosDados} aoFechar={() => setDialogo(null)} aoAvisar={(a) => aoAvisarDosDados?.(a)} />
      )}
    </div>
  );
}

/** Os botões vêm de `acoes` (a API diz o que a pessoa pode fazer agora) e do `precisa_aprovacao` do simular (VEN-02). */
function BotoesDaVenda({ venda, semCadastro, precisaGerente, ocupado, blocoRef, aoExecutar, aoCopiarLink, aoResponder, aoPerder, aoApagarDados }: { venda?: VendaDetalhe; semCadastro: boolean; precisaGerente: boolean; ocupado: boolean; blocoRef?: (el: Element | null) => void; aoExecutar: (a: Acao) => void; aoCopiarLink: () => void; aoResponder: () => void; aoPerder: () => void; aoApagarDados?: () => void }) {
  const principal = (rotulo: string, a: Acao) => (
    <Button variante="solido" disabled={ocupado} onClick={() => aoExecutar(a)}>
      {rotulo}
    </Button>
  );
  // No painel branco, as ações de apoio são quietas; a sólida é uma por estado (referência).
  const secundario = (rotulo: string, a: Acao) => (
    <Button variante="quieto" disabled={ocupado} onClick={() => aoExecutar(a)}>
      {rotulo}
    </Button>
  );

  if (!venda) {
    if (semCadastro)
      return (
        <div ref={blocoRef} className="flex flex-col gap-2">
          {principal("Salvar interessado", "interessado")}
        </div>
      );
    return (
      <div ref={blocoRef} className="flex flex-col gap-2">
        {precisaGerente ? principal("Pedir aprovação do gerente", "pedir_aprovacao") : principal("Salvar proposta e enviar ao cliente", "enviar")}
        {secundario("Salvar como interessado", "interessado")}
      </div>
    );
  }

  const a = venda.acoes;
  const botoes: ReactNode[] = [];
  // Na proposta enviada, a ação do estado é registrar a resposta do cliente: ela é a sólida, e o reenvio fica quieto.
  const respostaPrincipal = a.registrar_resposta && !(a.pedir_aprovacao && precisaGerente);
  if (a.pedir_aprovacao && precisaGerente) botoes.push(<span key="pedir">{principal("Pedir aprovação do gerente", "pedir_aprovacao")}</span>);
  else if (a.enviar) {
    const rotulo = venda.status === "interessado" ? "Salvar proposta e enviar ao cliente" : "Reenviar proposta";
    botoes.push(<span key="enviar">{respostaPrincipal ? secundario(rotulo, "enviar") : principal(rotulo, "enviar")}</span>);
  }
  // VEN-15: o link existe só para a proposta enviada e aberta (`proposta` ou `negociacao`); a API recusa o resto.
  if (a.enviar && venda.status !== "interessado")
    botoes.push(
      <Button key="link" variante="quieto" disabled={ocupado} onClick={aoCopiarLink}>
        Copiar link
      </Button>,
    );
  if (a.editar) botoes.push(<span key="salvar">{secundario("Salvar alterações", "salvar")}</span>);
  if (a.registrar_resposta)
    botoes.unshift(
      <Button key="resposta" variante={respostaPrincipal ? "solido" : "quieto"} disabled={ocupado} onClick={aoResponder}>
        Registrar resposta do cliente
      </Button>,
    );
  if (a.perder)
    botoes.push(
      <Button key="perder" variante="quieto" disabled={ocupado} onClick={aoPerder}>
        Marcar como perdida
      </Button>,
    );
  if (aoApagarDados)
    botoes.push(
      <Button key="apagar" variante="quieto" disabled={ocupado} onClick={aoApagarDados}>
        Apagar dados do interessado
      </Button>,
    );
  if (venda.status === "aguardando_aprovacao" && venda.aprovacao?.pedido_id)
    botoes.push(
      <Link key="pedido" href={`/aprovacoes/${venda.aprovacao.pedido_id}`} className="wl-btn wl-btn--quiet no-underline">
        Ver o pedido
      </Link>,
    );
  if (botoes.length === 0) return null;
  return <div className="flex flex-col gap-2 [&>span>button]:w-full [&>button]:w-full [&>a]:w-full">{botoes}</div>;
}
