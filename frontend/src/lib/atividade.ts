"use client";

import { useEffect, useState } from "react";

// Sessão do painel (ADR 0046, item 2): a API derruba depois de 1 hora sem `renovar`. Por isso o painel só renova e só consulta
// sozinho (contadores) enquanto a pessoa está usando a tela. Numa aba esquecida, nada chama a API, e a sessão cai no prazo.

/** Depois deste tempo sem toque, tecla ou rolagem, a tela deixa de consultar sozinha. */
export const LIMITE_DE_USO_MS = 10 * 60_000;

/** A pessoa está usando a tela? Aba à vista e algum gesto dentro do limite. */
export function emUso(ultimaAtividade: number, agora: number, abaVisivel: boolean, limite: number = LIMITE_DE_USO_MS): boolean {
  return abaVisivel && agora - ultimaAtividade < limite;
}

const GESTOS = ["pointerdown", "keydown", "scroll", "touchstart"] as const;

/** `true` enquanto a pessoa usa a tela. Volta a `true` no primeiro gesto depois de uma pausa. */
export function useEmUso(limite: number = LIMITE_DE_USO_MS): boolean {
  const [ativo, setAtivo] = useState(true);

  useEffect(() => {
    let ultima = Date.now();
    const confere = () => setAtivo(emUso(ultima, Date.now(), document.visibilityState === "visible", limite));
    const gesto = () => {
      ultima = Date.now();
      confere();
    };
    const visibilidade = () => (document.visibilityState === "visible" ? gesto() : confere());
    for (const g of GESTOS) window.addEventListener(g, gesto, { passive: true });
    document.addEventListener("visibilitychange", visibilidade);
    const relogio = window.setInterval(confere, 30_000);
    return () => {
      for (const g of GESTOS) window.removeEventListener(g, gesto);
      document.removeEventListener("visibilitychange", visibilidade);
      window.clearInterval(relogio);
    };
  }, [limite]);

  return ativo;
}
