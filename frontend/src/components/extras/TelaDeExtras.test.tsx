// T-522 F2 · Administração › Extras (LOC-02) contra docs/telas/html/Extras-*.dc.html: só os extras, sem categorias, histórico,
// planos especiais, planos de compra nem regras de cobrança.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { contas, precos, type Eu } from "@/lib/api";
import { definirPrecosFalsos } from "@/testes/falsos/falso-precos";

const sessao = vi.hoisted(() => ({ eu: null as unknown }));
vi.mock("@/lib/sessao", () => ({ useSessao: () => ({ eu: sessao.eu as Eu, sair: async () => {} }) }));

import { TelaDeExtras } from "./TelaDeExtras";

async function entrar(email: string) {
  const r = await contas.entrar({ email, senha: "senhaforte123", aparelho: "desktop" });
  if (r.etapa === "configurar_2fa") await contas.configurar2fa(r.token_pre_2fa);
  if (r.etapa !== "pronto") await contas.verificar2fa(r.token_pre_2fa, { codigo: "123456" });
  sessao.eu = await contas.eu();
}

async function tela(): Promise<string> {
  const cache = new QueryClient();
  cache.setQueryData(["precos", "extras", "todos"], await precos.extras());
  return renderToStaticMarkup(
    <QueryClientProvider client={cache}>
      <TelaDeExtras />
    </QueryClientProvider>,
  );
}

const ordem = (h: string, trechos: string[]) => {
  let pos = -1;
  for (const t of trechos) {
    const i = h.indexOf(t, pos + 1);
    expect(i, t).toBeGreaterThan(pos);
    pos = i;
  }
};

beforeEach(() => definirPrecosFalsos(null));

describe("Extras", () => {
  it("loc_02_extras: título, botão, painel e os quatro extras do seed com valor e cobrança", async () => {
    await entrar("mariana@motorapida.com.br");
    const h = await tela();
    ordem(h, ["Administração", "Extras", "Itens que a locadora cobra junto com a locação.", "Novo extra", "Extras da locação", "Ativos", "Desativados", "Capacete extra", "R$ 3,00", "Baú traseiro", "R$ 2,00", "Proteção contra roubo e furto", "R$ 6,00", "Condutor adicional", "R$ 4,00"]);
    expect(h).toContain("Por período");
    expect(h).toContain("Mudar o valor vale só para locações novas.");
    expect(h).toContain('aria-label="Editar Capacete extra"');
    expect(h).toContain('aria-label="Desativar Capacete extra"');
  });

  it("t522_sem_o_que_saiu: nada de categoria, histórico, planos especiais, planos de compra nem regras de cobrança", async () => {
    await entrar("mariana@motorapida.com.br");
    const h = await tela();
    for (const saiu of ["Nova categoria", "Histórico de preços", "Planos especiais", "Planos de compra", "Regras de cobrança", "Tabelas de preço"]) expect(h, saiu).not.toContain(saiu);
  });

  it("usr_09_so_o_administrador: os outros perfis veem o aviso, sem lista", async () => {
    await entrar("rodrigo@motorapida.com.br");
    const h = await tela();
    expect(h).toContain("Só o administrador mexe nos extras.");
    expect(h).not.toContain("Capacete extra");
  });

  it("loc_02_api_dos_extras: cria, altera o valor e desativa; o desativado sai da lista de ativos", async () => {
    const criado = await precos.criarExtra({ nome: "Luva", valor_centavos: 1000, cobranca: "unica" });
    expect(criado).toMatchObject({ nome: "Luva", valor_centavos: 1000, cobranca: "unica", ativo: true });
    expect((await precos.alterarExtra(criado.id, { valor_centavos: 1200 })).valor_centavos).toBe(1200);
    await precos.desativarExtra(criado.id);
    expect((await precos.extras({ ativo: true })).map((e) => e.nome)).not.toContain("Luva");
    expect((await precos.extras()).find((e) => e.id === criado.id)?.ativo).toBe(false);
  });

  it("a API recusa extra sem nome ou sem valor, no campo certo", async () => {
    await expect(precos.criarExtra({ nome: " ", valor_centavos: 100, cobranca: "unica" })).rejects.toMatchObject({ campos: { nome: expect.anything() } });
    await expect(precos.criarExtra({ nome: "Luva", valor_centavos: 0, cobranca: "unica" })).rejects.toMatchObject({ campos: { valor_centavos: expect.anything() } });
  });
});
