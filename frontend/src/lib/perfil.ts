// Meu perfil (docs/api/perfil.md, USR-10 a USR-17): só texto e formato do que a API manda. Nenhum perfil é flexionado aqui, salvo
// as duas formas das opções de "Como devemos escrever", que a referência do dono escreve inteiras (CA-538-25).
import type { AparelhoConectado, CamposDoPerfil, Eu, FormaDeTratamento, GrupoDeAviso, NotificacaoDoSino } from "@/lib/api";
import { dataCurta, diaDe, horaCurta } from "@/lib/formatos";

const MS_DO_DIA = 86_400_000;

/** Dias de calendário (America/Sao_Paulo) entre dois instantes; hoje é 0, ontem é 1. */
function diasAtras(iso: string, agora: Date): number {
  const dia = (s: string) => Date.parse(`${s}T00:00:00Z`);
  return Math.round((dia(diaDe(agora.toISOString())) - dia(diaDe(iso))) / MS_DO_DIA);
}

/** "hoje", "ontem", "há 12 dias" (até 30), "há 2 meses" (completos), "há 1 ano" (`USR-13`). */
export function tempoDaSenha(iso: string, agora: Date): string {
  const d = diasAtras(iso, agora);
  if (d <= 0) return "hoje";
  if (d === 1) return "ontem";
  if (d <= 30) return `há ${d} dias`;
  const anos = Math.floor(d / 365);
  if (anos >= 1) return anos === 1 ? "há 1 ano" : `há ${anos} anos`;
  const meses = Math.max(1, Math.floor(d / 30));
  return meses === 1 ? "há 1 mês" : `há ${meses} meses`;
}

/** "trocada há 2 meses · 07 ago" no computador, "trocada em 07 ago" no celular. Sem data, sem texto (`USR-13`). */
export function linhaDaSenha(iso: string | null | undefined, agora: Date, celular = false): string {
  if (!iso) return "";
  return celular ? `trocada em ${dataCurta(iso)}` : `trocada ${tempoDaSenha(iso, agora)} · ${dataCurta(iso)}`;
}

/** "agora" (menos de 5 minutos), "hoje, 09:12", "ontem, 21:14" ou "07 out, 21:14" (`USR-14`). */
export function ultimoUso(iso: string, agora: Date): string {
  if (agora.getTime() - new Date(iso).getTime() < 5 * 60_000) return "agora";
  const d = diasAtras(iso, agora);
  const hora = horaCurta(iso);
  if (d <= 0) return `hoje, ${hora}`;
  if (d === 1) return `ontem, ${hora}`;
  return `${dataCurta(iso)}, ${hora}`;
}

/** "Chrome no Windows"; sem reconhecer, "Navegador desconhecido". Nenhum IP na tela. */
export const nomeDoAparelho = (a: Pick<AparelhoConectado, "aparelho">): string => a.aparelho.trim() || "Navegador desconhecido";

const ESTE_DO_CELULAR: Record<string, string> = { ios: "Este iPhone", android: "Este Android" };

/** No celular, a sessão atual diz "Este iPhone", "Este Android" ou "Este computador"; a API manda o `sistema`. */
export function nomeNoCelular(a: AparelhoConectado): string {
  if (!a.atual) return nomeDoAparelho(a);
  return ESTE_DO_CELULAR[a.sistema ?? ""] ?? "Este computador";
}

/** Embaixo do aparelho: "Fortaleza, CE · agora"; sem cidade, só o último uso. No celular, "agora · Fortaleza". */
export function linhaDoAparelho(a: AparelhoConectado, agora: Date, celular = false): string {
  const uso = ultimoUso(a.ultimo_uso, agora);
  const cidade = a.cidade?.trim();
  if (!cidade) return uso;
  return celular ? `${uso} · ${cidade.split(",")[0]}` : `${cidade} · ${uso}`;
}

type DoisFatores = Eu["dois_fatores"];

/** A frase de obrigação da `USR-13`; `perfil` é o do cadastro. Vazio quando não é obrigatória. */
export function obrigacaoDasDuasEtapas(d: DoisFatores, perfil: Eu["perfil"]): string {
  if (!d.obrigatorio) return "";
  if (d.obrigatorio_por === ("plataforma" as string)) return "obrigatória para a equipe Giro";
  if (d.obrigatorio_por === "empresa") return "obrigatória na empresa";
  if (perfil === "financeiro") return "obrigatória para o financeiro";
  if (perfil === "administrador") return "obrigatória para administradores";
  return "obrigatória na empresa";
}

/** "aplicativo autenticador · obrigatória para administradores"; no celular, "aplicativo autenticador · ativa". */
export function linhaDasDuasEtapas(d: DoisFatores, perfil: Eu["perfil"], celular = false): string {
  if (celular) return `aplicativo autenticador · ${d.ativo ? "ativa" : "desligada"}`;
  const obrigacao = obrigacaoDasDuasEtapas(d, perfil);
  return obrigacao ? `aplicativo autenticador · ${obrigacao}` : "aplicativo autenticador";
}

export const rotuloDoApelido = (forma: FormaDeTratamento): string => (forma === "feminino" ? "Como prefere ser chamada" : forma === "masculino" ? "Como prefere ser chamado" : "Primeiro nome ou apelido");

/** As duas formas do perfil, só para as opções de "Como devemos escrever" (a API manda a forma que vale em `rotulo_perfil`). */
const PERFIL_NEUTRO: Record<Eu["perfil"], string> = { administrador: "Administrador", gerente: "Gerente", vendedor: "Vendedor", vistoriador: "Vistoriador", financeiro: "Financeiro" };
const PERFIL_FEMININO: Record<Eu["perfil"], string> = { administrador: "Administradora", gerente: "Gerente", vendedor: "Vendedora", vistoriador: "Vistoriadora", financeiro: "Financeiro" };

export function opcoesDaForma(perfil: Eu["perfil"]): { valor: FormaDeTratamento; rotulo: string }[] {
  return [
    { valor: "", rotulo: `Sem escolha (${PERFIL_NEUTRO[perfil]})` },
    { valor: "feminino", rotulo: `Feminino (${PERFIL_FEMININO[perfil]})` },
    { valor: "masculino", rotulo: `Masculino (${PERFIL_NEUTRO[perfil]})` },
  ];
}

/** O que a tela mostra do `eu` mesmo quando o Backend 1 ainda não mandou os campos novos: cai no que já existe. */
export type PerfilParaATela = Omit<CamposDoPerfil, "troca_email_pendente"> & { troca_email_pendente: CamposDoPerfil["troca_email_pendente"] };

const NEUTRO = PERFIL_NEUTRO;
export function perfilDaTela(eu: Eu): PerfilParaATela {
  const iniciais = eu.iniciais ?? eu.nome.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]?.toUpperCase() ?? "").join("");
  const rotuloPerfil = eu.rotulo_perfil ?? NEUTRO[eu.perfil];
  const todas = eu.perfil === "administrador" || eu.perfil === "financeiro";
  return {
    apelido: eu.apelido ?? "",
    como_chamar: eu.como_chamar ?? eu.nome.split(/\s+/)[0] ?? "",
    iniciais,
    foto_url: eu.foto_url ?? null,
    tema: eu.tema ?? "claro",
    forma_de_tratamento: eu.forma_de_tratamento ?? "",
    senha_trocada_em: eu.senha_trocada_em ?? null,
    troca_email_pendente: eu.troca_email_pendente ?? null,
    rotulo_perfil: rotuloPerfil,
    rotulo_filiais: eu.rotulo_filiais ?? (todas ? `Todas (${eu.filiais.length})` : eu.filiais.map((f) => f.nome_curto).join(", ")),
    cartao: eu.cartao ?? { nome: eu.nome, iniciais, foto_url: eu.foto_url ?? null, linha: rotuloPerfil },
  };
}

/** Os cinco avisos da `USR-17`, na ordem da tela, com o texto fixo de cada linha. */
export const TEXTO_DOS_AVISOS: Record<GrupoDeAviso, { titulo: string; apoio: string }> = {
  parcela_atrasada: { titulo: "Parcela atrasada", apoio: "quando um cliente passa do vencimento" },
  aprovacao_pedida: { titulo: "Aprovação pedida", apoio: "desconto, cancelamento ou estorno" },
  manutencao_chegando: { titulo: "Manutenção chegando", apoio: "óleo e revisão pelos km" },
  documento_vencendo: { titulo: "Documento vencendo", apoio: "CRLV, seguro e IPVA" },
  resumo_do_dia: { titulo: "Resumo do dia por e-mail", apoio: "todo dia às 19h" },
};

/** Os avisos do painel da plataforma (`PLT-23`), com o texto de cada linha de "Avisos para mim" (Plat-Meu-perfil). */
export const TEXTO_DOS_AVISOS_DO_PAINEL: Record<string, { titulo: string; apoio: string }> = {
  empresa_nova: { titulo: "Empresa nova", apoio: "a compra ou a equipe cria uma empresa" },
  teste_acabando: { titulo: "Teste acabando sem forma de pagamento", apoio: "3 dias antes do fim do teste" },
  fatura_atrasada: { titulo: "Fatura atrasada", apoio: "quando a empresa vira inadimplente" },
  cartao_recusado: { titulo: "Cartão recusado", apoio: "na 2ª recusa, sem nova tentativa" },
  empresa_suspensa: { titulo: "Empresa suspensa", apoio: "pela falta de pagamento ou pela equipe" },
  cancelamento_marcado: { titulo: "Cancelamento marcado", apoio: "quando o administrador marca ou desfaz" },
  suporte_bloqueado: { titulo: "Suporte bloqueado pela empresa", apoio: "o administrador bloqueia o acesso do suporte" },
};

/** "Hoje, 09:12", "Ontem, 18:10" ou "06 out" (`USR-17`, atividade recente). */
export function quandoDaAtividade(iso: string, agora: Date): string {
  const d = diasAtras(iso, agora);
  if (d <= 0) return `Hoje, ${horaCurta(iso)}`;
  if (d === 1) return `Ontem, ${horaCurta(iso)}`;
  return dataCurta(iso);
}

/** O contador do sino: "9+" acima de 9 (`AUT-22`). Sem não lida, sem contador. */
export const contadorDoSino = (naoLidas: number): string | null => (naoLidas <= 0 ? null : naoLidas > 9 ? "9+" : String(naoLidas));

/** O `link` do aviso é um caminho interno da locadora; qualquer outra coisa não é seguida (`AUT-22`). */
export function linkSeguro(n: { link?: string | null }, origem: string = typeof window === "undefined" ? "http://localhost" : window.location.origin): string | null {
  const link = n.link;
  // Controle (tab, nova linha, retorno...) e barra invertida: o navegador os tira ou os trata como "/", e "/<tab>/evil.com" vira "//evil.com".
  if (!link || !/^\/(?!\/)/.test(link) || /[\u0000-\u001f\u007f\\]/.test(link)) return null;
  try {
    const url = new URL(link, origem);
    return url.origin === new URL(origem).origin ? url.pathname + url.search + url.hash : null;
  } catch {
    return null;
  }
}

/** "há 5 min", "há 2 h", "ontem" ou "07 out": a hora do aviso na lista do sino. */
export function quandoDoAviso(iso: string, agora: Date): string {
  const minutos = Math.floor((agora.getTime() - new Date(iso).getTime()) / 60_000);
  if (minutos < 1) return "agora";
  if (minutos < 60) return `há ${minutos} min`;
  if (minutos < 24 * 60 && diasAtras(iso, agora) <= 0) return `há ${Math.floor(minutos / 60)} h`;
  return diasAtras(iso, agora) === 1 ? "ontem" : dataCurta(iso);
}

/** Nome do tipo na primeira linha do pop-up do sino. Só os avisos que têm chave em "Avisos para mim"; o resto vem do próprio título. */
const NOMES_NO_SINO: Record<string, string> = {
  ...Object.fromEntries((["parcela_atrasada", "aprovacao_pedida", "manutencao_chegando", "documento_vencendo"] as const).map((g) => [g, TEXTO_DOS_AVISOS[g].titulo])),
  // Painel (PLT-23): `tipo` é o grupo, o nome vai em cima e `titulo` é a linha de baixo. Os urgentes não têm chave, mas têm nome.
  ...Object.fromEntries(Object.entries(TEXTO_DOS_AVISOS_DO_PAINEL).map(([g, t]) => [g, t.titulo])),
  compra_espera: "Compra que espera a equipe",
  ligar_para_empresa: "Ligar para a empresa",
  acesso_bloqueado: "Acesso da equipe bloqueado",
};

/** As duas linhas de um aviso no pop-up. A API manda um texto só (`titulo`): quando ele vem como "Assunto: detalhe", divide ali. */
export function linhasDoAviso(n: { tipo: string; titulo: string }): { titulo: string; detalhe: string | null } {
  const nome = NOMES_NO_SINO[n.tipo];
  if (nome) return { titulo: nome, detalhe: n.titulo.startsWith(`${nome}: `) ? n.titulo.slice(nome.length + 2) : n.titulo };
  const corte = n.titulo.indexOf(": ");
  return corte > 0 ? { titulo: n.titulo.slice(0, corte), detalhe: n.titulo.slice(corte + 2) } : { titulo: n.titulo, detalhe: null };
}

/** Avisos em blocos "Hoje", "Ontem" ou "07 out", na ordem em que a API mandou (mais recentes primeiro). */
export function avisosPorDia<A extends { criado_em: string }>(avisos: readonly A[], agora: Date): { dia: string; avisos: A[] }[] {
  const blocos: { dia: string; avisos: A[] }[] = [];
  for (const a of avisos) {
    const d = diasAtras(a.criado_em, agora);
    const dia = d <= 0 ? "Hoje" : d === 1 ? "Ontem" : dataCurta(a.criado_em);
    const ultimo = blocos.at(-1);
    if (ultimo?.dia === dia) ultimo.avisos.push(a);
    else blocos.push({ dia, avisos: [a] });
  }
  return blocos;
}

/** A hora no pop-up: "há 32 min" hoje; "ontem, 18:10" ontem; antes disso, só a hora (o dia está no título do bloco). */
export function horaNoSino(iso: string, agora: Date): string {
  const d = diasAtras(iso, agora);
  if (d <= 0) return quandoDoAviso(iso, agora);
  return d === 1 ? `ontem, ${horaCurta(iso)}` : horaCurta(iso);
}
