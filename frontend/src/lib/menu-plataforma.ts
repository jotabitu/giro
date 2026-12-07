import {
  Building2,
  CreditCard,
  FileText,
  Landmark,
  LayoutGrid,
  Receipt,
  Rocket,
  Settings,
  ShieldCheck,
  Tag,
  UserCog,
  UserMinus,
  type LucideIcon,
} from "lucide-react";
import type { GrupoMenuPlataforma, NavegacaoPlataforma } from "@/lib/api";

/**
 * Rota e ícone de cada `chave` do menu da plataforma (docs/api/plataforma.md, "Menu: `navegacao`"). O que aparece, o rótulo e a
 * ordem vêm da API (PLT-09); a tela só liga a chave à rota. Chave que a tela ainda não conhece fica de fora.
 */
const DESTINOS: Record<string, { href: string; icone: LucideIcon }> = {
  visao_geral: { href: "/plataforma", icone: LayoutGrid },
  empresas: { href: "/plataforma/empresas", icone: Building2 },
  implantacoes: { href: "/plataforma/implantacoes", icone: Rocket },
  cancelamentos: { href: "/plataforma/cancelamentos", icone: UserMinus },
  cobranca: { href: "/plataforma/cobranca", icone: CreditCard },
  financeiro: { href: "/plataforma/financeiro", icone: Landmark },
  despesas: { href: "/plataforma/despesas", icone: Receipt },
  notas: { href: "/plataforma/notas", icone: FileText },
  planos: { href: "/plataforma/planos", icone: Tag },
  equipe: { href: "/plataforma/equipe", icone: UserCog },
  auditoria: { href: "/plataforma/auditoria", icone: ShieldCheck },
  configuracoes: { href: "/plataforma/configuracoes", icone: Settings },
};

export type ItemDaPlataforma = { chave: string; rotulo: string; href: string; icone: LucideIcon; ativo: boolean; total?: number };
export type GrupoDaPlataforma = { rotulo?: string; itens: ItemDaPlataforma[] };

/** Rota do item e das telas abaixo dele; a Visão geral só vale na própria rota, porque todas as outras começam com ela. */
function estaEm(rota: string, href: string, chave: string): boolean {
  if (chave === "visao_geral") return rota === href;
  return rota === href || rota.startsWith(`${href}/`);
}

/** Liga o menu pronto da API às rotas e aos ícones, com a rota ativa e os contadores. */
export function montarMenuDaPlataforma(grupos: GrupoMenuPlataforma[], rotaAtual: string, contadores: Partial<Record<string, number>> = {}): GrupoDaPlataforma[] {
  return grupos
    .map((g) => ({
      rotulo: g.grupo ?? undefined,
      itens: g.itens.flatMap((i): ItemDaPlataforma[] => {
        const destino = DESTINOS[i.chave];
        if (!destino) return [];
        const total = i.contador ? contadores[i.contador] : undefined;
        return [{ chave: i.chave, rotulo: i.rotulo, href: destino.href, icone: destino.icone, ativo: estaEm(rotaAtual, destino.href, i.chave), total: total && total > 0 ? total : undefined }];
      }),
    }))
    .filter((g) => g.itens.length > 0);
}

/** `navegacao` ainda não chegou na resposta (backend da leva 1 em andamento): menu vazio, e a tela segue de pé. */
export function gruposDoEu(nav: NavegacaoPlataforma | undefined): GrupoMenuPlataforma[] {
  return nav?.menu ?? [];
}

const ROTULO_DA_FUNCAO: Record<string, string> = {
  dono: "Dono · acesso total",
  suporte: "Suporte",
  financeiro: "Financeiro",
  sucesso: "Sucesso do cliente",
};

export const rotuloDaFuncao = (funcao: string): string => ROTULO_DA_FUNCAO[funcao] ?? funcao;

export function iniciaisDoNome(nome: string): string {
  return nome
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() ?? "")
    .join("");
}
