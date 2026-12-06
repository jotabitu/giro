// T-503 1c · A busca da lista de vendas vai para a API como `busca`, junto com os outros filtros; vazia, não vai.
import { beforeEach, describe, expect, it, vi } from "vitest";

const get = vi.hoisted(() => vi.fn(async () => ({ proximo: null, anterior: null, resultados: [] })));
vi.mock("./http", () => ({ http: { get }, chamarArquivo: vi.fn() }));

import { vendasApi } from "./vendas";

describe("vendasApi.listar", () => {
  beforeEach(() => get.mockClear());

  it("test_ven_19_manda_a_busca_com_os_filtros", async () => {
    await vendasApi.listar({ aba: "vendidas", mes: "2026-10", busca: "VEN-0177" });
    expect(get).toHaveBeenCalledWith("/api/vendas/", expect.objectContaining({ aba: "vendidas", mes: "2026-10", busca: "VEN-0177" }));
  });

  it("test_ven_19_busca_vazia_nao_vai", async () => {
    await vendasApi.listar({ aba: "abertas", busca: "" });
    expect(get).toHaveBeenCalledWith("/api/vendas/", expect.objectContaining({ busca: undefined }));
  });
});
