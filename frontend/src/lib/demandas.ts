// Demandas do Giro (PLT-24 a PLT-28, T-543). Só arrumação para a tela: totais, rótulos, o que cada versão aceita,
// a linha do tempo do Git e a branch sugerida vêm da API.
import type { EstadoDoGit, OpcaoDasDemandas, ResumoDaDemanda, StatusDeDemanda, VersaoDoApp } from "@/lib/api";
import { dataCurta } from "@/lib/formatos";

export type Visao = "lista" | "kanban";
/** Filtro de responsável: todas, só as minhas, só as sem responsável ou o id de uma pessoa. */
export type FiltroDeResponsavel = "todas" | "minhas" | "sem" | `${number}`;
/** Versão escolhida no kanban: o id, o backlog ou todas as demandas abertas. */
export type EscolhaDeVersao = number | "backlog" | "todas";

export const visaoDaUrl = (v: string | null): Visao => (v === "lista" ? "lista" : "kanban");

export function filtroDaUrl(v: string | null): FiltroDeResponsavel {
  if (v === "minhas" || v === "sem") return v;
  if (v && /^\d+$/.test(v)) return v as `${number}`;
  return "todas";
}

export function rotuloDe(opcoes: readonly OpcaoDasDemandas[], valor: string): string {
  return opcoes.find((o) => o.valor === valor)?.rotulo ?? valor;
}

/** "lançada em 14 dez", "previsão 20 dez" ou nada. */
export function dataDaVersao(v: Pick<VersaoDoApp, "status" | "previsao" | "lancada_em">): string {
  if (v.status === "lancada" && v.lancada_em) return `lançada em ${dataCurta(v.lancada_em)}`;
  if (v.previsao && v.status !== "cancelada") return `previsão ${dataCurta(v.previsao)}`;
  return "";
}

export const plural = (n: number, um: string, varios: string): string => `${n} ${n === 1 ? um : varios}`;

/** "2 de 5 entregues · 8 de 13 pontos"; sem pontos, só as demandas. */
export function progressoDaVersao(t: VersaoDoApp["totais"]): string {
  if (t.demandas === 0) return "Nenhuma demanda";
  const demandas = `${t.entregues} de ${plural(t.demandas, "entregue", "entregues")}`;
  return t.pontos > 0 ? `${demandas} · ${t.pontos_entregues} de ${plural(t.pontos, "ponto", "pontos")}` : demandas;
}

export const percentualEntregue = (t: VersaoDoApp["totais"]): number => (t.demandas === 0 ? 0 : (100 * t.entregues) / t.demandas);

export function filtrarDemandas(demandas: readonly ResumoDaDemanda[], filtro: FiltroDeResponsavel, euId: number, busca: string): ResumoDaDemanda[] {
  const termo = busca.trim().toLocaleLowerCase("pt-BR");
  return demandas.filter((d) => {
    if (filtro === "minhas" && d.responsavel?.id !== euId) return false;
    if (filtro === "sem" && d.responsavel !== null) return false;
    if (filtro !== "todas" && filtro !== "minhas" && filtro !== "sem" && d.responsavel?.id !== Number(filtro)) return false;
    if (!termo) return true;
    return [d.titulo, d.codigo, d.git.branch].some((t) => t.toLocaleLowerCase("pt-BR").includes(termo));
  });
}

export function daVersao(demandas: readonly ResumoDaDemanda[], escolha: EscolhaDeVersao | null): ResumoDaDemanda[] {
  if (escolha === "todas") return [...demandas];
  const id = escolha === "backlog" ? null : escolha;
  return demandas.filter((d) => d.versao_id === id);
}

/** As demandas de cada coluna, na ordem que a API mandou (prioridade e número). */
export function porColuna(demandas: readonly ResumoDaDemanda[], colunas: readonly string[]): Record<string, ResumoDaDemanda[]> {
  const grupos: Record<string, ResumoDaDemanda[]> = Object.fromEntries(colunas.map((c) => [c, []]));
  for (const d of demandas) grupos[d.status]?.push(d);
  return grupos;
}

export const recebeDemanda = (v: Pick<VersaoDoApp, "status"> | null | undefined): boolean => !v || v.status === "em_desenvolvimento" || v.status === "planejada";

/** O kanban abre em todas as demandas, como o quadro do produto; o seletor troca para uma versão ou o backlog. */
export function escolhaDaUrl(v: string | null, versoes: readonly VersaoDoApp[]): EscolhaDeVersao {
  if (v === "backlog") return "backlog";
  const id = Number(v);
  if (v && Number.isInteger(id) && versoes.some((s) => s.id === id)) return id;
  return "todas";
}

/** A demanda como fica depois de ir para outra coluna, para o quadro mudar antes da resposta. */
export function moverNoQuadro(demandas: readonly ResumoDaDemanda[], id: number, status: StatusDeDemanda): ResumoDaDemanda[] {
  return demandas.map((d) => (d.id === id ? { ...d, status } : d));
}

/** A frase de cada coluna que o GitHub move sozinho (PLT-28). Desligado, nenhuma. */
export function dicaDaColuna(coluna: string, git: Pick<EstadoDoGit, "ligada" | "branch_de_entrega">): string | null {
  if (!git.ligada) return null;
  if (coluna === "em_andamento") return "Entra sozinha quando a branch é criada";
  if (coluna === "em_revisao") return "Entra sozinha quando o PR é aberto";
  if (coluna === "entregue") return `Entra sozinha no merge na ${git.branch_de_entrega}`;
  return null;
}

/**
 * Branch sugerida enquanto a demanda nova é escrita. A API manda o prefixo de cada tipo e o próximo código; a regra de
 * montagem é a mesma de `branch_sugerida` no backend (PLT-28): o prefixo, o código e até 5 palavras do título.
 */
export function branchSugerida(prefixo: string, codigo: string, titulo: string): string {
  const palavras = titulo
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .match(/[a-z0-9]+/g);
  const lesma = (palavras ?? []).slice(0, 5).join("-").slice(0, 40).replace(/^-+|-+$/g, "");
  return lesma ? `${prefixo}/${codigo}-${lesma}` : `${prefixo}/${codigo}`;
}

/** "há 5 min", "há 2 h", "ontem" ou "14 dez": quando foi a última leitura do GitHub ou o commit. */
export function haQuanto(iso: string, agora: Date): string {
  const minutos = Math.floor((agora.getTime() - new Date(iso).getTime()) / 60000);
  if (minutos < 1) return "agora";
  if (minutos < 60) return `há ${minutos} min`;
  if (minutos < 24 * 60) return `há ${Math.floor(minutos / 60)} h`;
  if (minutos < 48 * 60) return "ontem";
  return dataCurta(iso);
}

/** Imagens de referência (PLT-24): o que a API aceita. A API confere de novo, pelo conteúdo. */
export const TIPOS_DE_IMAGEM = ["image/png", "image/jpeg", "image/webp"] as const;
export const TAMANHO_MAXIMO_DA_IMAGEM = 10 * 1024 * 1024;

/** Por que a imagem não vai, antes de enviar; `null` se pode ir. */
export function problemaDaImagem(arquivo: Pick<File, "type" | "size">): string | null {
  if (!(TIPOS_DE_IMAGEM as readonly string[]).includes(arquivo.type)) return "Envie uma imagem PNG, JPG ou WebP.";
  if (arquivo.size > TAMANHO_MAXIMO_DA_IMAGEM) return "A imagem passa de 10 MB.";
  return null;
}

/** As imagens de um colar (Ctrl+V). O print colado vem como "image.png"; ganha um nome que diz o que é. */
export function imagensDaColagem(dados: DataTransfer | null): File[] {
  if (!dados) return [];
  return Array.from(dados.files)
    .filter((f) => f.type.startsWith("image/"))
    .map((f, i) => (f.name && f.name !== "image.png" ? f : new File([f], i === 0 ? "print-colado.png" : `print-colado-${i + 1}.png`, { type: f.type })));
}

/** "240 KB", "1,2 MB". */
export function tamanhoLegivel(bytes: number): string {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / (1024 * 1024)).toLocaleString("pt-BR", { maximumFractionDigits: 1 })} MB`;
}
