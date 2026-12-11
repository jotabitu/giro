// Cliente HTTP do painel da plataforma (ADR 0046, itens 2 e 3). É separado do da empresa (http.ts) de propósito: nenhuma tela do
// painel reaproveita por engano o access, a filial ou o modo suporte da locadora. Mesma origem; o access fica só em memória e o
// refresh vai no cookie `__Host-giro_refresh` (HttpOnly), que o navegador manda sozinho para /api/plataforma/auth/renovar/.
import { ErroApi } from "./tipos";
import { lerErro, montarUrl, type OpcoesDaChamada } from "./http";

export type OpcoesDoPainel = Pick<OpcoesDaChamada, "corpo" | "query" | "token" | "semSessao" | "comCookie">;

let access: string | null = null;
let renovando: Promise<string> | null = null;
const ouvintes = new Set<() => void>();

export function accessDoPainel(): string | null {
  return access;
}

export function definirAccessDoPainel(token: string | null) {
  access = token;
}

/** Avisa quando a sessão do painel acabou no meio do uso (renovação recusada, 401 `sessao_encerrada`). */
export function aoPerderSessaoDoPainel(ouvinte: () => void): () => void {
  ouvintes.add(ouvinte);
  return () => ouvintes.delete(ouvinte);
}

function perdeuSessao() {
  access = null;
  ouvintes.forEach((o) => o());
}

async function enviar(metodo: string, caminho: string, o: OpcoesDoPainel, token: string | null): Promise<Response> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  // `renovar` e `sair` exigem o cabeçalho (ADR 0013).
  if (o.comCookie) headers["X-Requested-With"] = "giro";
  let corpo: BodyInit | undefined;
  if (o.corpo instanceof FormData) corpo = o.corpo;
  else if (o.corpo !== undefined) {
    headers["Content-Type"] = "application/json";
    corpo = JSON.stringify(o.corpo);
  }
  try {
    return await fetch(montarUrl(caminho, o.query), { method: metodo, headers, body: corpo, credentials: "same-origin", cache: "no-store" });
  } catch {
    throw new ErroApi(0, "sem_conexao", "Sem conexão com o servidor. Confira a internet e tente de novo.");
  }
}

/** Troca o cookie de refresh por um access novo. Uma renovação por vez: as chamadas que falham juntas esperam a mesma. */
export function renovarAccessDoPainel(): Promise<string> {
  renovando ??= (async () => {
    try {
      const r = await enviar("POST", "/api/plataforma/auth/renovar/", { comCookie: true }, null);
      if (!r.ok) throw await lerErro(r);
      const { access: novo } = (await r.json()) as { access: string };
      access = novo;
      return novo;
    } finally {
      renovando = null;
    }
  })();
  return renovando;
}

/** Códigos de 401 que não são "access vencido": repetir com outro access não resolve. */
const NAO_RENOVA = new Set(["credenciais_invalidas"]);

export async function chamarPainel<T>(metodo: string, caminho: string, o: OpcoesDoPainel = {}): Promise<T> {
  const comSessao = !o.semSessao && !o.token && !o.comCookie;
  const token = o.semSessao ? null : (o.token ?? access);
  let r = await enviar(metodo, caminho, o, token);

  if (r.status === 401 && comSessao) {
    const erro = await lerErro(r.clone());
    if (erro.codigo === "sessao_encerrada") {
      if (access === token) perdeuSessao();
      throw erro;
    }
    if (!NAO_RENOVA.has(erro.codigo)) {
      // Outra pessoa entrou enquanto esta chamada voava: repete com o access novo, sem renovar.
      if (access && access !== token) {
        r = await enviar(metodo, caminho, o, access);
      } else {
        try {
          await renovarAccessDoPainel();
        } catch {
          if (access === token) perdeuSessao();
          throw erro;
        }
        r = await enviar(metodo, caminho, o, access);
      }
    }
  }

  if (!r.ok) {
    const erro = await lerErro(r);
    // Um 401 atrasado da sessão que já acabou não derruba a sessão nova.
    if (erro.status === 401 && comSessao && !NAO_RENOVA.has(erro.codigo) && (access === token || access === null)) perdeuSessao();
    throw erro;
  }
  if (r.status === 204) return undefined as T;
  return (await r.json()) as T;
}

export const httpPainel = {
  get: <T>(caminho: string, query?: OpcoesDoPainel["query"]) => chamarPainel<T>("GET", caminho, { query }),
  post: <T>(caminho: string, corpo?: unknown, o: Omit<OpcoesDoPainel, "corpo"> = {}) => chamarPainel<T>("POST", caminho, { ...o, corpo }),
  patch: <T>(caminho: string, corpo?: unknown) => chamarPainel<T>("PATCH", caminho, { corpo }),
  put: <T>(caminho: string, corpo?: unknown) => chamarPainel<T>("PUT", caminho, { corpo }),
  delete: <T>(caminho: string) => chamarPainel<T>("DELETE", caminho),
};
