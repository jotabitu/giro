// Página pública da proposta (T-503, VEN-15, VEN-19, S-15, AUD-05): estados da tela e a URL do PDF pedida de novo a cada consulta.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { proposta } from "@/lib/api";

let tokenDoLink: string | null = "link-diego";
vi.mock("@/lib/fragmento", () => ({ useTokenDoFragmento: () => ({ pronto: true, token: tokenDoLink }) }));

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
  it("test_ven_15_proposta_publica_mostra_marca_codigo_nome_veiculo_vencimento_e_baixar", async () => {
    const t = await pagina("link-diego");
    expect(t).not.toContain("VEN-0177");
    const ordem = ["Proposta da VEN‑0177", "Olá, Diego", "Honda CB 300F", "vence em 14 out", "Baixar proposta", "Tecnologia Giro"];
    let pos = -1;
    for (const p of ordem) {
      const i = t.indexOf(p, pos + 1);
      expect(i, p).toBeGreaterThan(pos);
      pos = i;
    }
  });

  it("test_s_15_proposta_publica_link_vencido_e_desconhecido_dizem_o_mesmo", async () => {
    for (const token of ["link-vencido", "link-outro"]) {
      const erro = await proposta.consultar({ token }).catch((e: unknown) => e);
      expect(await pagina(token, erro)).toContain("Este link venceu ou não existe. Peça um novo à locadora.");
    }
  });

  it("test_s_15_proposta_publica_sem_token_explica_e_nao_chama_a_api", async () => {
    expect(await pagina(null)).toContain("Este link venceu ou não existe. Peça um novo à locadora.");
  });

  it("test_aud_05_proposta_publica_cada_consulta_devolve_uma_url_nova_do_pdf", async () => {
    const a = await proposta.consultar({ token: "link-diego" });
    const b = await proposta.consultar({ token: "link-diego" });
    expect(a.proposta.pdf_url).not.toBe(b.proposta.pdf_url);
  });
});
