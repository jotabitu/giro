// Host do painel da plataforma (ADR 0046, item 3): admin.<DOMINIO_BASE>, no desenvolvimento admin.localhost.
// SUBDOMINIO_PLATAFORMA e DOMINIO_BASE são lidos em execução pelo middleware, como a landing (host-landing.ts).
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
 * `?proximo=` do login (ADR 0046, B2). Só vale um caminho que começa com `/plataforma/`, sem `..`, sem `\`,
 * sem esquema (`algo:`) e sem `//`, tanto como veio quanto depois de decodificado (até 2 vezes, para não passar
 * `%2e%2e` nem `%252e%252e`). Qualquer outro valor vira `null`, e a pessoa cai em `/plataforma`.
 */
export function proximoSeguro(valor: string | null | undefined): string | null {
  if (!valor || !valor.startsWith("/plataforma/")) return null;
  let atual = valor;
  for (let volta = 0; volta < 3; volta++) {
    if (perigoso(atual)) return null;
    let decodificado: string;
    try {
      decodificado = decodeURIComponent(atual);
    } catch {
      return null;
    }
    if (decodificado === atual) return valor;
    atual = decodificado;
  }
  // Ainda mudava na terceira volta: três camadas de codificação não são um caminho de tela.
  return null;
}

/** Caminho que a pessoa estava abrindo, para voltar a ele depois do login. */
export function loginComProximo(caminho: string): string {
  const seguro = proximoSeguro(caminho);
  return seguro ? `/plataforma/entrar?proximo=${encodeURIComponent(seguro)}` : "/plataforma/entrar";
}
