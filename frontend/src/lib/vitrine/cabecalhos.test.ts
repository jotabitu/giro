// T-483 · cabeçalhos do site público no next.config.ts (ADR 0045, itens 6 e 7): nada em cache e a seleção fora dos buscadores.
import { describe, expect, it } from "vitest";
import config from "../../../next.config";

type Regra = { source: string; headers: { key: string; value: string }[] };

describe("next.config · cabeçalhos da vitrine", async () => {
  const regras = (await config.headers!()) as Regra[];
  const de = (source: string) => regras.find((r) => r.source === source);

  it("test_ven_24_vitrine_e_veiculo_nunca_ficam_em_cache", () => {
    expect(de("/vitrine/:path*")?.headers).toContainEqual({ key: "Cache-Control", value: "no-store" });
  });

  it("test_ven_24_selecao_sai_com_noindex_no_cabecalho", () => {
    expect(de("/vitrine/selecao/:path*")?.headers).toContainEqual({ key: "X-Robots-Tag", value: "noindex, nofollow" });
  });

  it("test_ven_24_a_vitrine_e_o_veiculo_nao_levam_x_robots_tag", () => {
    expect(de("/vitrine/:path*")?.headers.some((h) => h.key === "X-Robots-Tag")).toBe(false);
  });
});
