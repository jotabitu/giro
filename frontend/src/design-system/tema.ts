import { aplicarTema, type Tema } from "./marca";

/** Escolha da pessoa em Meu perfil (USR-16). É o valor de `tema` que a API guarda e devolve no `eu`. */
export type PreferenciaDeTema = "claro" | "escuro" | "sistema";

export const PREFERENCIAS_DE_TEMA: ReadonlyArray<{ valor: PreferenciaDeTema; rotulo: string }> = [
  { valor: "claro", rotulo: "Claro" },
  { valor: "escuro", rotulo: "Escuro" },
  { valor: "sistema", rotulo: "Do sistema" },
];

/** Última escolha, guardada no aparelho só para a página já abrir no tema certo (a API continua sendo a fonte). */
export const CHAVE_DO_TEMA = "giro-tema";

const CONSULTA_ESCURO = "(prefers-color-scheme: dark)";

export function preferenciaValida(valor: unknown): PreferenciaDeTema {
  return valor === "escuro" || valor === "sistema" ? valor : "claro";
}

/** `sistema` segue o aparelho; qualquer outro valor desconhecido cai em claro. */
export function resolverTema(preferencia: unknown, sistemaEscuro: boolean): Tema {
  const p = preferenciaValida(preferencia);
  if (p === "sistema") return sistemaEscuro ? "dark" : "light";
  return p === "escuro" ? "dark" : "light";
}

/**
 * Script do <head>, antes da primeira pintura, para a página não piscar de claro para escuro.
 * Texto fixo, sem dado do usuário: a CSP o aceita pelo nonce da requisição.
 */
export const SCRIPT_DO_TEMA_INICIAL =
  `try{var p=localStorage.getItem("${CHAVE_DO_TEMA}");var d=p==="escuro"||(p==="sistema"&&matchMedia("${CONSULTA_ESCURO}").matches);` +
  `document.documentElement.setAttribute("data-theme",d?"dark":"light")}catch(e){}`;

/**
 * Navegador: aplica a preferência, guarda no aparelho e, em `sistema`, acompanha a troca do aparelho.
 * Devolve a função que para de acompanhar.
 */
export function aplicarPreferenciaDeTema(preferencia: unknown): () => void {
  const p = preferenciaValida(preferencia);
  const consulta = window.matchMedia(CONSULTA_ESCURO);
  aplicarTema(resolverTema(p, consulta.matches));
  try {
    window.localStorage.setItem(CHAVE_DO_TEMA, p);
  } catch {
    // Armazenamento bloqueado: o tema vale nesta página e a API continua guardando a escolha.
  }
  if (p !== "sistema") return () => {};
  const aoTrocar = (e: MediaQueryListEvent) => aplicarTema(resolverTema(p, e.matches));
  consulta.addEventListener("change", aoTrocar);
  return () => consulta.removeEventListener("change", aoTrocar);
}

/** Ao sair da conta: esquece a escolha guardada no aparelho e volta ao tema claro (tela de entrada). */
export function esquecerTemaGuardado(): void {
  try {
    window.localStorage.removeItem(CHAVE_DO_TEMA);
  } catch {
    // sem armazenamento, nada a esquecer
  }
  aplicarTema("light");
}
