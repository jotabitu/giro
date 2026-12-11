// Única porta do servidor do Next para a API pública da vitrine (ADR 0045, itens 2 e 4). Só este módulo chama
// /api/publico/vitrine/ a partir do servidor, e só ele monta os cabeçalhos: X-Forwarded-Host (o host do pedido, para o Django
// achar a empresa), X-Forwarded-For (o IP que o nginx gravou, para os limites por IP) e X-Forwarded-Proto, sempre "https" (valor
// nosso, não do visitante; sem ele o Django de produção responde 301). Nenhum outro cabeçalho do visitante passa: nem cookie, nem
// Authorization. Sem cache entre pedidos (no-store): o `cache()` do React vale só dentro de um pedido.
import { cache } from "react";
import { headers } from "next/headers";
import { notFound } from "next/navigation";
import { subdominioDaEmpresa } from "./host";
import type { CabecalhoDaVitrine, PaginaDaSelecao, PaginaDaVitrine, PaginaDoVeiculo } from "./tipos";

/**
 * O resultado de uma leitura. `nao_encontrada` é o 404 único da API (`aberta` diz só se /vitrine abre); `fechada` é qualquer outra
 * resposta que não é 200 nem esse 404, como o 403 da empresa cancelada.
 */
export type Leitura<T> = { tipo: "ok"; dados: T } | { tipo: "nao_encontrada"; aberta: boolean } | { tipo: "fechada" };

export type PedidoDaVitrine = { host: string; xff: string | null };

const IP_VALIDO = /^[0-9a-fA-F:.,\s]{1,200}$/;
const HOST_VALIDO = /^[a-z0-9.-]+(:\d{1,5})?$/i;
const TEMPO_LIMITE_MS = 8000;

function urlInterna(): string {
  return process.env.API_URL_INTERNA ?? "http://backend:8000";
}

/**
 * Os únicos cabeçalhos que o servidor manda ao Django: dois vêm do pedido (host e IP) e um é nosso. O `X-Forwarded-Proto: https` é
 * fixo (o visitante chegou por https no nginx): sem ele, o Django de produção (`SECURE_SSL_REDIRECT` com `SECURE_PROXY_SSL_HEADER`)
 * vê esta chamada interna por http e responde 301, e a vitrine cai em "Application error" (T-540). No desenvolvimento não muda nada.
 */
export function cabecalhosDaChamada(pedido: PedidoDaVitrine): Record<string, string> {
  const saida: Record<string, string> = { Accept: "application/json", "X-Forwarded-Host": pedido.host, "X-Forwarded-Proto": "https" };
  if (pedido.xff && IP_VALIDO.test(pedido.xff)) saida["X-Forwarded-For"] = pedido.xff;
  return saida;
}

export async function chamarVitrine<T>(caminho: string, pedido: PedidoDaVitrine, buscar: typeof fetch = fetch): Promise<Leitura<T>> {
  const r = await buscar(`${urlInterna()}/api/publico/vitrine/${caminho}`, {
    method: "GET",
    headers: cabecalhosDaChamada(pedido),
    cache: "no-store",
    redirect: "manual",
    signal: AbortSignal.timeout(TEMPO_LIMITE_MS),
  });
  if (r.status === 200) return { tipo: "ok", dados: (await r.json()) as T };
  if (r.status === 404) {
    let aberta = false;
    try {
      const corpo = (await r.json()) as { aberta?: unknown };
      aberta = corpo.aberta === true;
    } catch {
      /* corpo que não é JSON: tratada como vitrine fechada */
    }
    return { tipo: "nao_encontrada", aberta };
  }
  if (r.status === 403) return { tipo: "fechada" };
  // 429, 5xx e o resto: erro de verdade (a página de erro do Next), nunca a "não encontrada", que não pode dizer o motivo.
  throw new Error(`Vitrine indisponível (${r.status}).`);
}

/** O pedido atual (host e IP), ou `null` quando o host não é de uma empresa: aí nem se chama a API (ADR 0045, item 2). */
export const pedidoAtual = cache(async (): Promise<PedidoDaVitrine | null> => {
  const h = await headers();
  const host = h.get("host");
  if (!host || !HOST_VALIDO.test(host) || !subdominioDaEmpresa(host)) return null;
  return { host, xff: h.get("x-forwarded-for") };
});

export async function protocoloAtual(): Promise<string | null> {
  return (await headers()).get("x-forwarded-proto");
}

async function ler<T>(caminho: string): Promise<Leitura<T>> {
  const pedido = await pedidoAtual();
  if (!pedido) return { tipo: "nao_encontrada", aberta: false };
  return chamarVitrine<T>(caminho, pedido);
}

export const lerVitrine = cache(() => ler<PaginaDaVitrine>(""));
export const lerVeiculo = cache((codigo: string) => ler<PaginaDoVeiculo>(`veiculos/${encodeURIComponent(codigo)}/`));
export const lerSelecao = cache((codigo: string) => ler<PaginaDaSelecao>(`selecoes/${encodeURIComponent(codigo)}/`));

/** Marca da empresa e se /vitrine abre, para a "não encontrada". `null` sem resposta 200 (host que não é de empresa, cancelada). */
export const lerCabecalho = cache(async (): Promise<CabecalhoDaVitrine | null> => {
  const l = await ler<CabecalhoDaVitrine>("cabecalho/");
  return l.tipo === "ok" ? l.dados : null;
});

/** A página só mostra o que a API manda: qualquer outra resposta vira a "não encontrada" única. */
export function dadosOuNaoEncontrada<T>(l: Leitura<T>): T {
  if (l.tipo === "ok") return l.dados;
  notFound();
}
