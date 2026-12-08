// Host do painel da plataforma (ADR 0046, item 3): admin.<DOMINIO_BASE>, no desenvolvimento admin.localhost.
// SUBDOMINIO_PLATAFORMA e DOMINIO_BASE são lidos em execução pelo middleware, como a landing (host-landing.ts).
import type { EscopoDoAmbiente } from "@/lib/api";
import { semPorta } from "@/lib/host-landing";

export function hostDaPlataforma(
  subdominio: string | undefined = process.env.SUBDOMINIO_PLATAFORMA,
  dominioBase: string | undefined = process.env.DOMINIO_BASE,
): string {
  const sub = (subdominio || "admin").trim().toLowerCase();
  return `${sub}.${semPorta(dominioBase || "localhost")}`;
}

export function ehHostDaPlataforma(
  host: string | null | undefined,
  subdominio: string | undefined = process.env.SUBDOMINIO_PLATAFORMA,
  dominioBase: string | undefined = process.env.DOMINIO_BASE,
): boolean {
  if (!host) return false;
  return semPorta(host) === hostDaPlataforma(subdominio, dominioBase);
}

/** O host admin lê o ambiente do urlconf público; os demais, o da empresa. O painel se reconhece pelo host, não pelo caminho (ADR 0046, adendo, item 3). */
export function escopoDaRota(host: string | null | undefined): EscopoDoAmbiente {
  return ehHostDaPlataforma(host) ? "plataforma" : "empresa";
}

/** `/plataforma` e tudo abaixo dele. */
export function ehCaminhoDaPlataforma(caminho: string): boolean {
  return caminho === "/plataforma" || caminho.startsWith("/plataforma/");
}

const ESQUEMA = /^[a-z][a-z0-9+.-]*:/i;

function perigoso(texto: string): boolean {
  // Controle e barra invertida: o navegador os trata como outro caractere ao navegar.
  if (/[\u0000-\u001f\u007f\\]/.test(texto)) return true;
  if (texto.includes("..") || texto.includes("//")) return true;
  const caminho = texto.split(/[?#]/)[0] ?? "";
  // Esquema ("javascript:", "https:") ou dois-pontos em qualquer segmento do caminho.
  return caminho.split("/").some((segmento) => ESQUEMA.test(segmento) || segmento.includes(":"));
}

/**
 * Caminho do painel sem o `/plataforma` da frente (ADR 0046, adendo, item 3). `usePathname()` pode devolver o caminho da barra
 * (`/empresas`) ou o interno de uma página reescrita (`/plataforma/empresas`); as duas formas dão a mesma rota.
 */
export function rotaDoPainel(caminho: string): string {
  if (caminho === "/plataforma") return "/";
  return caminho.startsWith("/plataforma/") ? caminho.slice("/plataforma".length) : caminho;
}

/** Rotas de entrada e rotas que não são tela: nunca valem como destino do login. */
const RECUSADAS = ["/entrar", "/convite", "/api", "/_next"];

/** Tira o `/plataforma` da frente quantas vezes vier (`/plataforma/plataforma/entrar`), só no caminho; a consulta fica. */
function semPrefixos(texto: string): string {
  let atual = texto;
  for (;;) {
    const puro = atual.split(/[?#]/)[0] ?? "";
    const sem = rotaDoPainel(puro);
    if (sem === puro) return atual;
    atual = sem + atual.slice(puro.length);
  }
}

function ehRecusada(caminho: string): boolean {
  const puro = (semPrefixos(caminho).split(/[?#]/)[0] ?? "").toLowerCase();
  return RECUSADAS.some((r) => puro === r || puro.startsWith(`${r}/`));
}

/**
 * `?proximo=` do login (ADR 0046, adendo, item 4). Só vale um caminho que começa com uma barra só, sem `..`, sem `\`, sem controle,
 * sem esquema nem `:` em segmento e sem `//`, tanto como veio quanto depois de decodificado (até 2 vezes, para não passar
 * `%2e%2e` nem `%252e%252e`). `/entrar`, `/convite`, `/api/...` e `/_next/...` são recusados. Um `/plataforma` na frente
 * (link antigo) sai antes de conferir. Qualquer outro valor vira `null`, e a pessoa cai em `/`.
 */
export function proximoSeguro(valor: string | null | undefined): string | null {
  if (!valor || !valor.startsWith("/") || valor.startsWith("//")) return null;
  const candidato = semPrefixos(valor);
  let atual = candidato;
  for (let volta = 0; volta < 3; volta++) {
    if (perigoso(atual) || !atual.startsWith("/") || atual.startsWith("//") || ehRecusada(atual)) return null;
    let decodificado: string;
    try {
      decodificado = decodeURIComponent(atual);
    } catch {
      return null;
    }
    if (decodificado === atual) return candidato;
    atual = decodificado;
  }
  // Ainda mudava na terceira volta: três camadas de codificação não são um caminho de tela.
  return null;
}

/** Caminho que a pessoa estava abrindo, para voltar a ele depois do login. */
export function loginComProximo(caminho: string): string {
  const seguro = proximoSeguro(caminho);
  return seguro && seguro !== "/" ? `/entrar?proximo=${encodeURIComponent(seguro)}` : "/entrar";
}
