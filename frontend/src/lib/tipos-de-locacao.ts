"use client";

import { useQuery } from "@tanstack/react-query";
import { locacoes } from "@/lib/api";

export const CHAVE_DOS_TIPOS = ["locacao-tipos"] as const;

/** LOC-18: os tipos que a Nova locação oferece (`GET /api/locacoes/tipos/`). Quem não cria locação recebe 403. */
export function useTiposDeLocacao() {
  return useQuery({ queryKey: CHAVE_DOS_TIPOS, queryFn: () => locacoes.tipos(), retry: false });
}

/** LOC-18: só some o que é da compra quando a API diz que está desligada; sem a resposta, a tela fica como sempre. */
export function useCompraDesligada(): boolean {
  return useTiposDeLocacao().data?.compra_ligada === false;
}
