// Host do site público da vitrine (ADR 0045, item 2): só o subdomínio de uma empresa abre /vitrine. O host da landing
// (DOMINIO_BASE, www., localhost) e o da plataforma (SUBDOMINIO_PLATAFORMA) caem na "não encontrada" sem chamar a API.
import { mostraLanding, semPorta } from "@/lib/host-landing";

const UM_ROTULO = /^[a-z0-9]([a-z0-9-]*[a-z0-9])?$/;

/** O subdomínio da empresa (`motorapida`), ou `null` quando o host não é de uma empresa. */
export function subdominioDaEmpresa(
  host: string | null | undefined,
  dominioBase: string | undefined = process.env.DOMINIO_BASE,
  plataforma: string | undefined = process.env.SUBDOMINIO_PLATAFORMA,
): string | null {
  if (!host) return null;
  const base = semPorta(dominioBase || "localhost");
  const nome = semPorta(host);
  if (mostraLanding(nome, base)) return null;
  const sufixo = `.${base}`;
  if (!nome.endsWith(sufixo)) return null;
  const sub = nome.slice(0, -sufixo.length);
  if (!UM_ROTULO.test(sub)) return null;
  if (sub === "www" || sub === (plataforma || "admin").trim().toLowerCase()) return null;
  return sub;
}

/** O endereço da página no próprio host: `https` no ar, o protocolo do pedido no desenvolvimento. */
export function origemDoHost(host: string, protocolo: string | null | undefined): string {
  const proto = protocolo === "http" ? "http" : "https";
  return `${proto}://${host}`;
}
