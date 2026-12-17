// Frota (D-25, USR-09): o vistoriador recebe a frota sem valores. Desde a ADR 0043 a lista não tem coluna "Diária": o preço é de cada veículo.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { contas, veiculos, type Eu } from "@/lib/api";

const sessao = vi.hoisted(() => ({ eu: null as unknown }));
vi.mock("@/lib/sessao", () => ({ useSessao: () => ({ eu: sessao.eu as Eu, sair: async () => {} }) }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push() {}, replace() {} }), usePathname: () => "/veiculos", useSearchParams: () => new URLSearchParams() }));

import { ListaVeiculos } from "./ListaVeiculos";

async function pagina(email: string): Promise<string> {
  const r = await contas.entrar({ email, senha: "senhaforte123", aparelho: "desktop" });
  if (r.etapa !== "pronto") {
    const v = await contas.verificar2fa(r.token_pre_2fa, { codigo: "123456" });
    if (v.etapa !== "pronto") throw new Error("esperava pronto");
  }
  sessao.eu = await contas.eu();
  const cache = new QueryClient();
  cache.setQueryData(["veiculos", { status: "todos", tipo: "todos", busca: "", cursor: undefined }], await veiculos.listar({ status: "todos" }));
  const html = renderToStaticMarkup(
    <QueryClientProvider client={cache}>
      <ListaVeiculos />
    </QueryClientProvider>,
  );
  return html.replace(/<[^>]+>/g, "|").replace(/\|+/g, "|");
}

describe("lista da frota por perfil", () => {
  it("gerente vê a frota sem a coluna Diária (o preço é de cada veículo, ADR 0043)", async () => {
    const t = await pagina("rodrigo@motorapida.com.br");
    expect(t).toContain("QXA-4B21");
    expect(t).not.toContain("Diária");
  });

  it("usr_09: vistoriador vê a frota sem nenhum valor em reais", async () => {
    const t = await pagina("joao@motorapida.com.br");
    expect(t).toContain("QXA-4B21");
    expect(t).toContain("Quilometragem");
    expect(t).not.toContain("Diária");
    expect(t).not.toMatch(/R\$ \d/);
    expect(t).not.toContain("Cadastrar veículo");
  });

  it.each([["vendedor", "bruna@motorapida.com.br"], ["financeiro", "financeiro@motorapida.com.br"]])("usr_09: %s lê a frota sem o botão de cadastro", async (_perfil, email) => {
    const t = await pagina(email);
    expect(t).toContain("QXA-4B21");
    expect(t).not.toContain("Cadastrar veículo");
  });
});

