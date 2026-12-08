import { QueryClient, QueryObserver } from "@tanstack/react-query";
import { describe, expect, it, vi } from "vitest";
import { dependeDaFilial, escolhaValida, invalidarFiliais, nomeDaEscolha, TODAS } from "./filial";

const CENTRO = { id: 1, nome: "Filial Centro", nome_curto: "Filial Centro", matriz: true, cidade: "Fortaleza", uf: "CE" };
const ALDEOTA = { id: 2, nome: "Filial Aldeota", nome_curto: "Filial Aldeota", matriz: false, cidade: "Fortaleza", uf: "CE" };
const admin = { pode_escolher_todas: true, resultados: [ALDEOTA, CENTRO] };
const gerente = { pode_escolher_todas: false, resultados: [ALDEOTA] };

describe("escolha da filial (USR-07)", () => {
  it("sem escolha guardada, usa a matriz e depois a primeira", () => {
    expect(escolhaValida(admin, null)).toBe("1");
    expect(escolhaValida(gerente, null)).toBe("2");
  });
  it("mantém a guardada quando ainda vale", () => {
    expect(escolhaValida(admin, "2")).toBe("2");
    expect(escolhaValida(admin, TODAS)).toBe(TODAS);
  });
  it("quem não pode escolher todas cai na própria filial", () => {
    expect(escolhaValida(gerente, TODAS)).toBe("2");
  });
  it("filial que saiu do escopo ou foi desativada é descartada", () => {
    expect(escolhaValida(gerente, "1")).toBe("2");
    expect(escolhaValida(admin, "9")).toBe("1");
  });
  it("pessoa sem filial fica sem escolha", () => {
    expect(escolhaValida({ pode_escolher_todas: false, resultados: [] }, "1")).toBeNull();
  });
  it("nome para o cabeçalho das telas", () => {
    expect(nomeDaEscolha(admin, TODAS)).toBe("Todas as filiais");
    expect(nomeDaEscolha(admin, "2")).toBe("Filial Aldeota");
    expect(nomeDaEscolha(admin, null)).toBeNull();
  });
  it("trocar de filial refaz tudo, menos a conta, a lista de filiais e a marca", () => {
    expect(dependeDaFilial(["contas-receber", {}])).toBe(true);
    expect(dependeDaFilial(["caixa", "hoje"])).toBe(true);
    expect(dependeDaFilial(["eu"])).toBe(false);
    expect(dependeDaFilial(["filiais-minhas"])).toBe(false);
    expect(dependeDaFilial(["marca"])).toBe(false);
  });
});

describe("fil_01 (T-536): a matriz criada no assistente entra na sessão sem recarregar", () => {
  it("fil_01_criar_filial_refaz_o_eu_que_alimenta_o_campo_filial_do_veiculo", async () => {
    const cliente = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    // A empresa recém-criada entra sem filial: o primeiro `eu` vem com `filiais: []`; depois da matriz, com ela.
    const lerEu = vi.fn().mockResolvedValueOnce({ id: 7, filiais: [] }).mockResolvedValue({ id: 7, filiais: [CENTRO] });
    // Como a SessaoProvider: a consulta fica montada, com validade de 5 minutos.
    const sessao = new QueryObserver(cliente, { queryKey: ["eu"], queryFn: lerEu, staleTime: 5 * 60_000 });
    const parar = sessao.subscribe(() => undefined);
    await vi.waitFor(() => expect(cliente.getQueryData(["eu"])).toEqual({ id: 7, filiais: [] }));

    await invalidarFiliais(cliente);

    expect(lerEu).toHaveBeenCalledTimes(2);
    expect(cliente.getQueryData<{ filiais: unknown[] }>(["eu"])?.filiais).toEqual([CENTRO]);
    parar();
  });

  it("fil_01_invalida_as_listas_de_filiais_e_a_sessao", async () => {
    const cliente = new QueryClient();
    const invalidar = vi.spyOn(cliente, "invalidateQueries");
    await invalidarFiliais(cliente);
    expect(invalidar.mock.calls.map(([filtro]) => filtro?.queryKey)).toEqual([["filiais-admin"], ["filiais-minhas"], ["eu"]]);
  });
});
