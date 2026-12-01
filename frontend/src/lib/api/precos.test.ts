// T-522 F2 · Extras na API real: rotas, métodos e filtros do contrato (docs/api/veiculos.md).
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { definirAccess } from "./http";
import { precosApi } from "./precos";

let fetchMock: ReturnType<typeof vi.fn>;
const chamada = (n: number) => fetchMock.mock.calls[n] as [string, RequestInit];

beforeEach(() => {
  fetchMock = vi.fn(async () => new Response(JSON.stringify({ resultados: [] }), { status: 200, headers: { "content-type": "application/json" } }));
  vi.stubGlobal("fetch", fetchMock);
  definirAccess("a");
});
afterEach(() => vi.unstubAllGlobals());

describe("precosApi", () => {
  it("loc_02_rotas_dos_extras: lista com filtro, cria, altera e desativa", async () => {
    const corpo = { nome: "Capacete extra", valor_centavos: 300, cobranca: "por_periodo" as const };
    await precosApi.extras({ ativo: true });
    await precosApi.extras();
    await precosApi.criarExtra(corpo);
    await precosApi.alterarExtra(2, { valor_centavos: 400 });
    await precosApi.desativarExtra(2);
    expect(fetchMock.mock.calls.map((c) => [(c as [string, RequestInit])[0], (c as [string, RequestInit])[1].method])).toEqual([
      ["/api/extras/?ativo=true", "GET"],
      ["/api/extras/", "GET"],
      ["/api/extras/", "POST"],
      ["/api/extras/2/", "PATCH"],
      ["/api/extras/2/desativar/", "POST"],
    ]);
    expect(JSON.parse(chamada(2)[1].body as string)).toEqual(corpo);
  });
});
