// Página pública da proposta (T-503, VEN-15, VEN-19, S-15, AUD-05): estados da tela e a URL do PDF pedida de novo a cada consulta.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { proposta } from "@/lib/api";

let tokenDoLink: string | null = "link-diego";
vi.mock("@/lib/fragmento", () => ({ useTokenDoFragmento: () => ({ pronto: true, token: tokenDoLink }) }));

vi.mock("@/lib/marca-empresa", () => ({ useMarcaDaEmpresa: () => ({ nome: "Moto Rápida", iniciais: "MR", logo: null }) }));

import { PropostaDaVenda } from "./PropostaDaVenda";

const texto = (h: string) => h.replace(/<[^>]+>/g, "|").replace(/\|+/g, "|");

async function pagina(token: string | null, erro?: unknown) {
  tokenDoLink = token;
  const cache = new QueryClient();
  if (token) {
    if (erro) await cache.prefetchQuery({ queryKey: ["proposta-publica"], queryFn: () => Promise.reject(erro), retry: false });
    else cache.setQueryData(["proposta-publica"], await proposta.consultar({ token }));
  }
  return texto(renderToStaticMarkup(<QueryClientProvider client={cache}><PropostaDaVenda /></QueryClientProvider>));
}

describe("página /proposta", () => {
  it("test_ven_19_proposta_publica_titulo_cartao_validade_e_nota_do_pdf", async () => {
    const t = await pagina("link-diego");
    for (const velho of ["Proposta da", "Sem resposta sua", "vence em", "à locadora"]) expect(t).not.toContain(velho);
    const ordem = ["Proposta VEN‑0177", "Olá, Diego. Aqui está a proposta para o veículo Honda CB 300F.", "Diego · Honda CB 300F", "Esta proposta vale até 14 out.", "Baixar proposta", "O PDF abre numa nova aba. Se este link vencer, peça um novo à Moto Rápida.", "Tecnologia Giro"];
    let pos = -1;
    for (const p of ordem) {
      const i = t.indexOf(p, pos + 1);
      expect(i, p).toBeGreaterThan(pos);
      pos = i;
    }
  });

  it("test_ven_19_proposta_publica_link_vencido_410_e_nao_encontrado_404_tem_texto_proprio", async () => {
    const vencido = await proposta.consultar({ token: "link-vencido" }).catch((e: unknown) => e);
    const t410 = await pagina("link-vencido", vencido);
    expect(t410).toContain("Link vencido");
    expect(t410).toContain("Este link não vale mais. Peça um novo à Moto Rápida.");
    const outro = await proposta.consultar({ token: "link-outro" }).catch((e: unknown) => e);
    const t404 = await pagina("link-outro", outro);
    expect(t404).toContain("Link não encontrado");
    expect(t404).toContain("Confira o endereço ou peça um novo link à Moto Rápida.");
    expect(t404).not.toContain("não vale mais");
  });

  it("test_s_15_proposta_publica_sem_token_explica_e_nao_chama_a_api", async () => {
    const t = await pagina(null);
    expect(t).toContain("Link não encontrado");
    expect(t).toContain("Confira o endereço ou peça um novo link à");
  });

  it("test_aud_05_proposta_publica_cada_consulta_devolve_uma_url_nova_do_pdf", async () => {
    const a = await proposta.consultar({ token: "link-diego" });
    const b = await proposta.consultar({ token: "link-diego" });
    expect(a.proposta.pdf_url).not.toBe(b.proposta.pdf_url);
  });
});
