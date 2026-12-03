import { describe, expect, it } from "vitest";
import { METADADOS_NAO_ENCONTRADA } from "@/lib/vitrine/metadados";
import CaminhoSemPagina, { dynamic, metadata } from "./page";

describe("VEN-24: caminho mais fundo no site da vitrine", () => {
  it("test_ven_24_cai_na_nao_encontrada_do_grupo_sem_indexacao", () => {
    expect(() => CaminhoSemPagina()).toThrow(expect.objectContaining({ digest: "NEXT_HTTP_ERROR_FALLBACK;404" }));
    expect(metadata).toBe(METADADOS_NAO_ENCONTRADA);
    expect(dynamic).toBe("force-dynamic");
  });
});
