// Meu perfil e o sino formatam datas e tempos relativos com a data de referência da API (a faixa "Data simulada"), não com o relógio do
// navegador (ADR 0021; achado 2 da conferência da T-538).
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Eu } from "@/lib/api";

const estado = vi.hoisted(() => ({ eu: null as unknown }));
vi.mock("@/lib/sessao", () => ({ CHAVE_DO_EU: ["eu"], useSessao: () => ({ eu: estado.eu as Eu, sair: async () => {} }) }));
vi.mock("next/navigation", () => ({ usePathname: () => "/perfil", useRouter: () => ({ push: () => {}, replace: () => {}, back: () => {} }), useSearchParams: () => new URLSearchParams("") }));
// O dia de referência da API é 07 out; o relógio do navegador (abaixo) está em dezembro.
vi.mock("@/lib/ambiente", async (original) => ({ ...(await original<typeof import("@/lib/ambiente")>()), useAgora: () => new Date("2026-10-07T15:00:00Z") }));

import { aparelhosFalsos, atividadeFalsa, atribuicaoFalsa, avisosFalsos } from "@/testes/falsos/falso-perfil";
import { euFalsoDe } from "@/testes/falsos/falso";
import { MeuPerfil } from "./MeuPerfil";

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date("2026-12-14T15:00:00Z"));
});
afterEach(() => vi.useRealTimers());

describe("datas simuladas no Meu perfil", () => {
  it("test_usr_13_data_de_referencia_e_nao_o_relogio_do_navegador", () => {
    estado.eu = euFalsoDe("mariana@motorapida.com.br");
    const c = new QueryClient();
    c.setQueryData(["perfil", "aparelhos"], { resultados: aparelhosFalsos, atribuicao_cidade: atribuicaoFalsa });
    c.setQueryData(["perfil", "avisos"], { resultados: avisosFalsos });
    c.setQueryData(["perfil", "atividade"], atividadeFalsa);
    const h = renderToStaticMarkup(
      <QueryClientProvider client={c}>
        <MeuPerfil />
      </QueryClientProvider>,
    );
    // Senha de 07 ago: com o relógio de 07 out são 2 meses; com o do navegador (14 dez) seriam 4.
    expect(h).toContain("trocada há 2 meses · 07 ago");
    expect(h).not.toContain("há 4 meses");
    // O aparelho de ontem (06 out) é "ontem" em relação a 07 out, não "06 out".
    expect(h).toContain("ontem, 21:14");
  });
});
