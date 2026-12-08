// Textos e tons do painel da plataforma, leva 1 (docs/api/plataforma.md). Rótulo, tom, contagem e ação vêm prontos da API (PLT-09, IMP-05);
// aqui só o que a tela escolhe: ordem das abas, rota de cada cartão e formatação.
import type { TomStatus } from "@/design-system";
import type { AbaDeFaturas, CategoriaDaAuditoriaDaPlataforma, DetalheDaFatura, ContagensDeEmpresas, EmpresaDaLista, SituacaoDaAba } from "@/lib/api";
import { diaDe, horaCurta, iniciais, dataHoraCurta, mascaraCnpj } from "@/lib/formatos";

export type AbaDeEmpresas = "todas" | SituacaoDaAba;

/** As abas da lista Empresas; o número de cada uma é o `contagens` da API. */
export const ABAS_DE_EMPRESAS: { valor: AbaDeEmpresas; rotulo: string; contagem: keyof ContagensDeEmpresas }[] = [
  { valor: "todas", rotulo: "Todas", contagem: "todas" },
  { valor: "em_teste", rotulo: "Em teste", contagem: "em_teste" },
  { valor: "com_problema", rotulo: "Com problema", contagem: "com_problema" },
  { valor: "saindo", rotulo: "Saindo", contagem: "saindo" },
];

/** Estados da empresa cliente (`PLT-01`, tabela de estados), para o filtro `?status=` da lista. */
export const ESTADOS_DE_EMPRESA = [
  { valor: "em_teste", rotulo: "Em teste" },
  { valor: "ativa", rotulo: "Ativa" },
  { valor: "inadimplente", rotulo: "Inadimplente" },
  { valor: "suspensa", rotulo: "Suspensa" },
  { valor: "pausada", rotulo: "Pausada" },
  { valor: "cancelada", rotulo: "Cancelada" },
] as const;

export const ORDENS_DE_EMPRESAS = [
  { valor: "-ultimo_acesso_em", rotulo: "Último acesso" },
  { valor: "nome", rotulo: "Nome" },
  { valor: "-criado_em", rotulo: "Mais novas" },
] as const;
export type OrdemDeEmpresas = (typeof ORDENS_DE_EMPRESAS)[number]["valor"];

const TOM_DA_SITUACAO: Record<string, TomStatus> = { info: "info", alerta: "alerta", perigo: "critico", sucesso: "sucesso", neutro: "neutro" };

/** O `tom` da situação vem da API (`info`, `alerta`, `perigo`, `sucesso`, `neutro`); `perigo` é o `critico` do selo. */
export const tomDaSituacao = (tom: string): TomStatus => TOM_DA_SITUACAO[tom] ?? "neutro";

/** Empresa apagada (AUD-08) vem sem nome: a tela mostra o CNPJ no lugar. */
export function nomeDaEmpresa(e: { nome_exibicao: string | null; cnpj: string | null }): string {
  if (e.nome_exibicao) return e.nome_exibicao;
  return e.cnpj ? mascaraCnpj(e.cnpj) : "Empresa apagada";
}

export function iniciaisDaEmpresa(e: Pick<EmpresaDaLista, "nome_exibicao" | "cnpj">): string {
  return e.nome_exibicao ? iniciais(e.nome_exibicao) : "—";
}

/** "Hoje, 09:12" no dia de hoje; antes disso, "06 out, 18:30". `null` (empresa que nunca entrou, ou apagada): "—". */
export function ultimoAcesso(iso: string | null, agora: Date = new Date()): string {
  if (!iso) return "—";
  return diaDe(iso) === diaDe(agora.toISOString()) ? `Hoje, ${horaCurta(iso)}` : dataHoraCurta(iso);
}

/** Cada cartão de "Precisam de você" abre a lista filtrada pelo mesmo código (o número do cartão bate com a lista). */
export const hrefDoCartao = (codigo: string): string => `/empresas?codigo=${encodeURIComponent(codigo)}`;

/** Cartão e `tom` do número: perigo para fatura atrasada, alerta para os outros. */
export const TOM_DO_CARTAO: Record<string, TomStatus> = { implantacao_parada: "alerta", fatura_atrasada: "critico", perto_do_limite: "alerta" };

/** A taxa de cancelamento vem em texto decimal ("1.60"); sem foto do mês vem `null` e a tela mostra "—". */
export function taxaDeCancelamento(texto: string | null): string {
  return texto === null ? "—" : `${Number(texto).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}%`;
}

export const ABAS_DA_AUDITORIA: { valor: "tudo" | CategoriaDaAuditoriaDaPlataforma; rotulo: string }[] = [
  { valor: "tudo", rotulo: "Tudo" },
  { valor: "suporte", rotulo: "Acessos de suporte" },
  { valor: "financeiro", rotulo: "Cobrança" },
  { valor: "configuracoes", rotulo: "Configurações" },
  { valor: "seguranca", rotulo: "Segurança" },
];

export const PERIODOS_DA_AUDITORIA_PLATAFORMA = [
  { valor: "7d", rotulo: "Últimos 7 dias" },
  { valor: "30d", rotulo: "Últimos 30 dias" },
  { valor: "90d", rotulo: "Últimos 90 dias" },
] as const;

/** "hoje, 08:02", "ontem" ou "07 out, 08:02" para a linha de apoio dos cartões da auditoria; sem momento, `undefined`. */
export function quandoFoi(iso: string | null, agora: Date = new Date()): string | undefined {
  if (!iso) return undefined;
  const dia = diaDe(iso);
  if (dia === diaDe(agora.toISOString())) return `hoje, ${horaCurta(iso)}`;
  if (dia === diaDe(new Date(agora.getTime() - 86_400_000).toISOString())) return "ontem";
  return dataHoraCurta(iso);
}

/** A acao "Entrar como suporte" só aparece com `acoes.entrar_como_suporte`; sem ela e com o suporte bloqueado, a frase da recusa (PLT-07). */
export const FRASE_DO_SUPORTE_BLOQUEADO = "O administrador da empresa bloqueou o acesso do suporte";

/** "Outubro de 2026" do `mes` (AAAA-MM-DD) da Visão geral. */
export function mesPorExtenso(iso: string): string {
  const t = new Intl.DateTimeFormat("pt-BR", { timeZone: "America/Sao_Paulo", month: "long", year: "numeric" }).format(new Date(`${iso}T12:00:00-03:00`));
  return t.charAt(0).toUpperCase() + t.slice(1);
}


/** "150 veículos · 3 filiais · 10 usuários": os limites do plano como a API mandou; sem limite (`null`), "sem limite de {coisa}". */
export function limitesDoPlano(l: { veiculos: number | null; filiais: number | null; usuarios: number | null }): string {
  return [
    l.veiculos === null ? "sem limite de veículos" : plural(l.veiculos, "veículo", "veículos"),
    l.filiais === null ? "sem limite de filiais" : plural(l.filiais, "filial", "filiais"),
    l.usuarios === null ? "sem limite de usuários" : plural(l.usuarios, "usuário", "usuários"),
  ].join(" · ");
}

export const ROTULO_DO_CICLO = { mensal: "Mensal", anual: "Anual" } as const;

/** "R$ 160,00 por mês" / "R$ 1.600,00 por ano": o preço que a API mandou, com o período do ciclo. */
export const precoNoCiclo = (centavos: number, ciclo: "mensal" | "anual", formatar: (c: number) => string): string => `${formatar(centavos)} ${ciclo === "anual" ? "por ano" : "por mês"}`;

/** "outubro" do `mes` (AAAA-MM-DD) da Cobrança: "Recebido em outubro", "Faturas de outubro". */
export function nomeDoMes(iso: string): string {
  return new Intl.DateTimeFormat("pt-BR", { timeZone: "America/Sao_Paulo", month: "long" }).format(new Date(`${iso}T12:00:00-03:00`));
}

/** As abas da Cobrança; o número de cada uma é o `contagens` da API. */
export const ABAS_DE_FATURAS: { valor: AbaDeFaturas; rotulo: string }[] = [
  { valor: "todas", rotulo: "Todas" },
  { valor: "atrasadas", rotulo: "Atrasadas" },
  { valor: "abertas", rotulo: "Em aberto" },
  { valor: "pagas", rotulo: "Pagas" },
];

/** Os marcos da régua (PLT-02), só para ler: a régua é fixa e não se edita (PLT-20). */
export const MARCOS_DA_REGUA = [
  { marco: "D-3", titulo: "Lembrete", canais: "e-mail" },
  { marco: "D0", titulo: "Vence hoje", canais: "e-mail e WhatsApp" },
  { marco: "D+3", titulo: "Atrasada", canais: "e-mail e WhatsApp" },
  { marco: "D+7", titulo: "Aviso de suspensão", canais: "e-mail e ligação" },
  { marco: "D+15", titulo: "Suspensa", canais: "só leitura" },
] as const;

/** Situação da fatura em texto, para a gaveta da fatura (a lista traz a `situacao` pronta; o detalhe traz só o `status`). */
/**
 * Cores do avatar de cada empresa na Cobrança (as da referência `Plat-Cobranca`). A API não manda cor da empresa: a tela escolhe
 * pela `id`, sempre a mesma, e o texto da sigla é branco (todas passam de 4,5:1 sobre branco).
 */
export const CORES_DO_AVATAR = ["#9a3412", "#7c3aed", "#0f766e", "#4d7c0f", "#be185d", "#1d4ed8", "#92400e", "#115e59"] as const;
export const corDoAvatar = (id: number): string => CORES_DO_AVATAR[Math.abs(id) % CORES_DO_AVATAR.length] ?? CORES_DO_AVATAR[0];

export const ROTULO_DO_STATUS_DA_FATURA: Record<DetalheDaFatura["status"], { rotulo: string; tom: TomStatus }> = {
  aberta: { rotulo: "Em aberto", tom: "info" },
  atrasada: { rotulo: "Atrasada", tom: "alerta" },
  paga: { rotulo: "Paga", tom: "sucesso" },
  cancelada: { rotulo: "Cancelada", tom: "neutro" },
};

/** "1 cobrança" / "6 cobranças"; "1 fatura atrasada" / "6 faturas atrasadas". */
export const plural = (n: number, um: string, varios: string) => `${n} ${n === 1 ? um : varios}`;
