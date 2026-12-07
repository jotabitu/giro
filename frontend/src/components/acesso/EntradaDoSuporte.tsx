"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import type { Eu } from "@/lib/api";
import { useTokenDoFragmento } from "@/lib/fragmento";
import { useGuardarSessao } from "@/lib/sessao";
import { entrarPeloLinkDoSuporte, mensagemDaEntrada, TEXTO_SAIU_DO_SUPORTE, TEXTO_SUPORTE_TERMINOU } from "@/lib/suporte";
import { Aviso } from "./Aviso";
import { PaginaAcesso } from "./PaginaAcesso";

// Contrato: docs/api/contas.md, "Página de entrada e faixa no frontend". Referência: Plat-Suporte-Acesso (lado da plataforma) e Modo-Suporte.

/**
 * `/suporte/entrar#<codigo>`: lê o código de uso único do fragmento (que `useTokenDoFragmento` apaga da barra antes de qualquer
 * chamada), troca pelo token de suporte uma vez só (`POST /api/auth/suporte/entrar/`, PLT-07), guarda o token só em memória,
 * confere com `GET /api/auth/eu/` e entra no início. Link já usado (410): a mensagem da API. Sem código, ou com 401, mostra que
 * o acesso terminou: o suporte não tem login na empresa, então não há botão de entrar.
 */
export function EntradaDoSuporte() {
  const { pronto, token: codigo } = useTokenDoFragmento();
  const saiu = useSearchParams().get("saiu") === "1";
  const router = useRouter();
  const guardarSessao = useGuardarSessao();
  const [falhou, setFalhou] = useState(false);
  const [mensagem, setMensagem] = useState<string | null>(null);
  // A troca em andamento fica na referência, não no efeito (ver `entrarPeloLinkDoSuporte`).
  const troca = useRef<Promise<Eu> | null>(null);

  useEffect(() => {
    if (!codigo || troca.current) return;
    entrarPeloLinkDoSuporte(troca, codigo)
      .then((eu) => {
        guardarSessao(eu);
        router.replace(eu.navegacao.inicio.rota);
      })
      .catch((e: unknown) => {
        setMensagem(mensagemDaEntrada(e));
        setFalhou(true);
      });
  }, [codigo, guardarSessao, router]);

  const entrando = !pronto || (codigo !== null && !falhou);
  if (entrando) {
    return (
      <PaginaAcesso titulo="Modo suporte">
        <p className="text-body text-ink-muted" aria-busy="true">
          Entrando no modo suporte…
        </p>
      </PaginaAcesso>
    );
  }

  if (mensagem) {
    return (
      <PaginaAcesso titulo="Modo suporte">
        <Aviso>{mensagem}</Aviso>
      </PaginaAcesso>
    );
  }

  const saida = saiu && !falhou;
  return (
    <PaginaAcesso titulo={saida ? TEXTO_SAIU_DO_SUPORTE : TEXTO_SUPORTE_TERMINOU}>
      <Aviso>
        {saida
          ? "Seu acesso de suporte foi encerrado. Para entrar de novo, abra um novo acesso pelo Giro."
          : "Para entrar de novo, abra um novo acesso pelo Giro. O suporte não tem login na empresa."}
      </Aviso>
    </PaginaAcesso>
  );
}
