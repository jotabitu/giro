"use client";

import { useEffect } from "react";
import { aplicarPreferenciaDeTema, PREFERENCIAS_DE_TEMA, type PreferenciaDeTema } from "../../tema";
import { SegmentedControl } from "../SegmentedControl/SegmentedControl";

/** Claro, Escuro e Do sistema, em largura cheia (painel Aparência de Meu perfil). Controlado: quem usa grava na API e passa o valor. */
export function SeletorDeTema({ valor, aoMudar }: { valor: PreferenciaDeTema; aoMudar: (valor: PreferenciaDeTema) => void }) {
  return <SegmentedControl rotulo="Tema" opcoes={PREFERENCIAS_DE_TEMA} valor={valor} aoMudar={aoMudar} cheio />;
}

/**
 * Aplica o tema da pessoa à página inteira. Monte uma vez na casca autenticada, com o `tema` do `eu`;
 * ao mudar a preferência (inclusive no seletor, antes de a API responder) o tema troca na hora.
 */
export function TemaDaPessoa({ preferencia }: { preferencia: PreferenciaDeTema }) {
  useEffect(() => aplicarPreferenciaDeTema(preferencia), [preferencia]);
  return null;
}
